from pathlib import Path
from secrets import token_urlsafe

if __name__ == "__main__":
    password = token_urlsafe(18)
    with Path(__file__).with_name(".env").open("x", encoding="utf8") as f:
        f.write(f"APP_PASSWORD={password}\nAUTH_SECRET={token_urlsafe(40)}\n")
    print("Local demo login: doctor /", password)
