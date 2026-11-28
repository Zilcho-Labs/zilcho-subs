import os
import sys
import uvicorn
from .app import create_app


def main():
    if "--reset-super" in sys.argv[1:]:
        from .accounts import Accounts, AuthError
        from .core import Store
        store = Store(os.environ.get("ZILCHO_CONFIG", "/config"))
        accounts = Accounts(store, store.config)
        try:
            username, temp = accounts.reset_super()
        except AuthError as e:
            print(str(e), file=sys.stderr)
            raise SystemExit(1) from None
        print(f"Super admin: {username}")
        print(f"Temporary password (valid 72 hours): {temp}")
        print("Two-step codes have been turned off. Sign in and choose a new password.")
        return
    uvicorn.run(create_app(), host=os.getenv("ZILCHO_BIND", "127.0.0.1"),
                port=int(os.getenv("ZILCHO_PORT", "8765")), access_log=False)


if __name__ == "__main__":
    main()
