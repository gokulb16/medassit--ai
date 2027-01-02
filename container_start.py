"""Initialize the dedicated container data volume, then drop privileges."""
import os
import pwd
from pathlib import Path
import sys

def main():
    account = pwd.getpwnam("medica")
    directory = Path("/data/medica")
    if os.getuid() == 0:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chown(directory, account.pw_uid, account.pw_gid)
        os.chmod(directory, 0o700)
        os.initgroups(account.pw_name, account.pw_gid)
        os.setgid(account.pw_gid)
        os.setuid(account.pw_uid)
        os.environ["HOME"] = account.pw_dir
    os.execv(sys.executable, [sys.executable, "/app/server.py"])

if __name__ == "__main__":
    main()
