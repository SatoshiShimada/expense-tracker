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

## normalized date column in database

```bash
sqlite> ALTER TABLE expenses ADD COLUMN nomalized TEXT;                            
sqlite> UPDATE expenses SET nomalized = strftime('%Y-%m-%d', date); 
sqlite> select date, nomalized from expenses; 
2025-10-27|2025-10-27
2025-9-27|           
2025-8-27|           
2025-7-27|           
2025-6-27|           
2025-5-27|           
2025-4-27|           
2025-3-27|           
2025-2-27|           
2025-1-27|           
2024-12-27|2024-12-27
sqlite> update expenses set nomalized = substr(date, 1, 5) || '0' || substr(date, 6) where length(substr(date, 6, instr(substr(date, 6), '-') -1)) = 1;
sqlite> update expenses set date = nomalized;
sqlite> alter table expenses drop column nomalized;
sqlite> .quit
```

