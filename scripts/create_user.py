"""建立帳號。用法：python -m scripts.create_user 帳號 姓名 [--department 部門] [--admin]"""

import argparse
import getpass

from utils import db_handler as db

parser = argparse.ArgumentParser()
parser.add_argument("username")
parser.add_argument("name")
parser.add_argument("--department", default="")
parser.add_argument("--admin", action="store_true")
args = parser.parse_args()

password = getpass.getpass("密碼（至少 8 碼）：")
if len(password) < 8:
    parser.error("密碼至少需要 8 碼")

db.init_db()
db.create_user(args.username, args.name, password, args.department, "ADMIN" if args.admin else "USER")
print(f"已建立帳號：{args.username}")
