"""Two independent HTTP processes and a shared SQLite file. Run with Python 3.10+."""
import json
import multiprocessing as mp
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import Request, urlopen

DDL = """
CREATE TABLE msg(chat TEXT, seq INTEGER, device TEXT, token TEXT, body TEXT,
 PRIMARY KEY(chat,seq), UNIQUE(chat,device,token));
CREATE TABLE follows(viewer TEXT, author TEXT, PRIMARY KEY(viewer,author));
CREATE TABLE post(id INTEGER PRIMARY KEY, author TEXT, token TEXT, body TEXT,
 mode TEXT, live INTEGER DEFAULT 1, UNIQUE(author,token));
CREATE TABLE jobs(id INTEGER PRIMARY KEY);
CREATE TABLE inbox(viewer TEXT, id INTEGER, PRIMARY KEY(viewer,id));
"""

def run(db, op, x):
    # SQLite serializes writes across processes. Read operations use a snapshot.
    db.execute("BEGIN" if op in ("sync","feed") else "BEGIN IMMEDIATE")
    def rows(sql,*args):
        return db.execute(sql,args).fetchall()
    if op == "send":
        chat, device, key, body = x
        existing = rows("SELECT seq,body FROM msg WHERE chat=? AND device=? AND token=?",
                        chat,device,key)
        if existing:
            seq,old = existing[0]
            return seq if old == body else "conflict"
        seq = rows("SELECT coalesce(max(seq),0)+1 FROM msg WHERE chat=?",chat)[0][0]
        db.execute("INSERT INTO msg VALUES(?,?,?,?,?)",(chat,seq,device,key,body))
        return seq
    if op == "sync":
        return rows("SELECT seq,body FROM msg WHERE chat=? AND seq>? ORDER BY seq LIMIT 100",*x)
    if op == "follow":
        db.execute("INSERT OR IGNORE INTO follows VALUES(?,?)",x)
    elif op == "unfollow":
        db.execute("DELETE FROM follows WHERE viewer=? AND author=?",x)
    elif op == "publish":
        author,key,body = x
        old = rows("SELECT id,body FROM post WHERE author=? AND token=?",author,key)
        if old:
            return old[0][0] if old[0][1] == body else "conflict"
        count = rows("SELECT count(*) FROM follows WHERE author=?",author)[0][0]
        mode = "pull" if count >= 3 else "push"  # tiny threshold for tests
        pid = db.execute("INSERT INTO post(author,token,body,mode) VALUES(?,?,?,?)",
                         (author,key,body,mode)).lastrowid
        if mode == "push":
            db.execute("INSERT INTO jobs VALUES(?)",(pid,))
        return pid
    elif op == "drain":
        db.execute("""INSERT OR IGNORE INTO inbox
            SELECT viewer,p.id FROM jobs j JOIN post p ON j.id=p.id
            JOIN follows f ON f.author=p.author WHERE p.live=1""")
        db.execute("DELETE FROM jobs")
    elif op == "hide":
        db.execute("UPDATE post SET live=0 WHERE id=? AND author=?",x)
    elif op == "feed":
        viewer,before = x
        return rows("""SELECT p.id,p.body FROM post p
            JOIN follows f ON f.author=p.author AND f.viewer=?
            LEFT JOIN inbox i ON i.id=p.id AND i.viewer=f.viewer
            WHERE p.live=1 AND (p.mode='pull' OR i.id IS NOT NULL)
            AND (? IS NULL OR p.id<?) ORDER BY p.id DESC LIMIT 2""",viewer,before,before)
    else:
        raise ValueError(op)
    return "ok"

def serve(path, pipe):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_POST(self):
            x = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            with closing(sqlite3.connect(path,timeout=10)) as db, db:
                result = run(db,self.path[1:],x)
            # Respond only after the transaction has committed.
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        pipe.send(server.server_port)
        server.serve_forever()

class Cluster(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = tmp.name + "/social.db"
        with closing(sqlite3.connect(path)) as db:
            db.executescript(DDL)
        self.nodes,self.ports = [],[]
        for _ in range(2):
            receiver,sender = mp.Pipe(False)
            node = mp.Process(target=serve,args=(path,sender),daemon=True)
            node.start()
            self.addCleanup(node.join,3)
            self.addCleanup(node.terminate)
            self.nodes.append(node)
            self.assertTrue(receiver.poll(10))
            self.ports.append(receiver.recv())
            receiver.close()
            sender.close()

    def call(self,node,op,*args):
        url = f"http://127.0.0.1:{self.ports[node]}/{op}"
        with urlopen(Request(url,data=json.dumps(args).encode()),timeout=15) as r:
            return json.load(r)

    def test_concurrent_retries(self):
        with ThreadPoolExecutor(6) as pool:
            ids = list(pool.map(lambda n:self.call(n%2,"send","room","phone","a","hi"),range(24)))
        self.assertEqual(ids,[1]*24)
        self.assertEqual(self.call(1,"send","room","phone","a","changed"),"conflict")

    def test_order(self):
        with ThreadPoolExecutor(6) as pool:
            ids = list(pool.map(lambda n:self.call(n%2,"send","room","phone",str(n),"hi"),range(24)))
        self.assertEqual(sorted(ids),list(range(1,25)))
        self.assertEqual(self.call(0,"sync","room",22),[[23,"hi"],[24,"hi"]])

    def test_reconnect(self):
        self.call(0,"send","room","phone","a","hi")
        self.nodes[0].terminate()
        self.nodes[0].join(3)
        self.assertFalse(self.nodes[0].is_alive())
        self.assertEqual(self.call(1,"send","room","phone","a","hi"),1)
        self.assertEqual(self.call(1,"sync","room",0),[[1,"hi"]])

    def test_hybrid_feed(self):
        for user in ("a","b","c"):
            self.call(0,"follow",user,"star")
        self.call(1,"follow","a","friend")
        self.call(0,"publish","friend","1","first")
        self.call(1,"publish","star","1","second")
        self.assertEqual(self.call(0,"feed","a",None),[[2,"second"]])
        self.call(1,"publish","friend","2","third")
        self.call(0,"drain")
        self.call(1,"drain")
        self.assertEqual(self.call(1,"feed","a",None),[[3,"third"],[2,"second"]])
        self.assertEqual(self.call(0,"feed","a",2),[[1,"first"]])

    def test_revocation(self):
        self.call(0,"follow","a","friend")
        self.call(1,"publish","friend","1","photo")
        self.assertEqual(self.call(0,"publish","friend","1","photo"),1)
        self.call(1,"drain")
        self.assertEqual(self.call(0,"feed","a",None),[[1,"photo"]])
        self.call(1,"unfollow","a","friend")
        self.assertEqual(self.call(0,"feed","a",None),[])
        self.call(1,"follow","a","friend")
        self.call(0,"hide",1,"friend")
        self.assertEqual(self.call(1,"feed","a",None),[])

if __name__ == "__main__":
    unittest.main(verbosity=2)
