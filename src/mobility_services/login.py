from mobility_services.auth import sign_in
from mobility_services.settings import load_settings


def main() -> None:
    path = sign_in(load_settings())
    print(f"Signed in, authentication record saved to {path}")


if __name__ == "__main__":
    main()
