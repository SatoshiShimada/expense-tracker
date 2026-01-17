# Development Note

## Preparation

```bash
sudo pip install flask
```

## Run

```bash
python app.py
```

then, access below URL via web browser.

```
http://127.0.0.1:5000/
```

## Preview database file

```bash
$ sqlite3 kakeibo.db
sqlite> .tables
categories       payment_methods  schema_version 
expenses         presets          users          
sqlite> SELECT * FROM presets;
1|a|日用品|-2|abc|b|jcb
sqlite> .quit
```

