"""Create the first Super Admin (use this in production instead of seed.py).

    python create_admin.py you@example.com "Your Name"
The password is prompted for (not stored in shell history)."""
import getpass
import sys

from app import create_app
from app.extensions import db
from app.models import User
from app.security import check_password_policy

if len(sys.argv) != 3:
    sys.exit('usage: python create_admin.py EMAIL "FULL NAME"')
email, name = sys.argv[1].strip().lower(), sys.argv[2].strip()
pw = getpass.getpass("Password: ")
if (msg := check_password_policy(pw)):
    sys.exit(msg)
app = create_app()
with app.app_context():
    if User.query.filter_by(email=email).first():
        sys.exit("That email already exists")
    u = User(email=email, full_name=name, role="super_admin")
    u.set_password(pw)
    db.session.add(u)
    db.session.commit()
    print("Super Admin created:", email)
