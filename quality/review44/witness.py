"""Two independent SQL fixtures in memory. No generated query inputs."""
import sqlite3
from contextlib import closing

with closing(sqlite3.connect(':memory:')) as db:
    db.executescript("""
        create table accounts(id integer primary key);
        create table invoices(account_id integer);
        insert into accounts values(1),(2);
        insert into invoices values(1);
    """)
    for _ in range(2):
        assert db.execute('select distinct a.id from accounts a join invoices i '
                          'on i.account_id=a.id order by a.id').fetchall()==[(1,)]
        assert db.execute('select distinct a.id from accounts a left join invoices i '
                          'on i.account_id=a.id order by a.id').fetchall()==[(1,),(2,)]
        db.execute('insert into invoices values(1)')
    print('Missing account reproduced and corrected with one and two invoices.')
