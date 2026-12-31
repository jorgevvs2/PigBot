import argparse
import getpass
import sys
from pathlib import Path

from sqlalchemy.orm import Session

from app.importer import PlannerError, import_planner
from app.persistence.database import get_engine
from app.persistence.models import LoginSession, User
from app.web.auth import MIN_PASSWORD_LENGTH, hash_password


def set_user(db: Session, username: str, display_name: str | None, password: str) -> bool:
    """Create the user, or change the password of an existing one. Returns True if created."""
    username = username.strip().lower()
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"A senha precisa ter pelo menos {MIN_PASSWORD_LENGTH} caracteres.")
    user = db.query(User).filter_by(username=username).one_or_none()
    created = user is None
    if user is None:
        user = User(username=username, display_name=username.capitalize())
        db.add(user)
    if display_name:
        user.display_name = display_name
    user.password_hash = hash_password(password)
    db.flush()
    db.query(LoginSession).filter_by(user_id=user.id).delete()
    db.commit()
    return created


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    user_parser = commands.add_parser("user", help="cria um usuário ou troca a senha dele")
    user_parser.add_argument("username")
    user_parser.add_argument("--name", help="nome mostrado no site")
    import_parser = commands.add_parser("import-planner", help="importa a planilha")
    import_parser.add_argument("path", type=Path)
    import_parser.add_argument("--dry-run", action="store_true", help="só confere, sem gravar")
    args = parser.parse_args()

    with Session(get_engine()) as db:
        try:
            if args.command == "user":
                password = getpass.getpass("Senha: ")
                if password != getpass.getpass("Repita a senha: "):
                    raise ValueError("As senhas não são iguais.")
                created = set_user(db, args.username, args.name, password)
                print("Usuário criado." if created else "Senha alterada.")
                return 0

            checks = import_planner(db, args.path)
            wrong = [check for check in checks if not check.matches]
            for check in wrong:
                print(f"{check.month:%m/%Y} {check.name}: {check.sheet} na planilha, {check.site}")
            print(f"{len(checks) - len(wrong)} de {len(checks)} totais conferem com a planilha.")
            if wrong:
                print("Nada foi gravado.")
                return 1
            if args.dry_run:
                print("Simulação: nada foi gravado.")
                return 0
            db.commit()
            print("Importação concluída.")
            return 0
        except (ValueError, PlannerError) as error:
            print(error, file=sys.stderr)
            return 1


if __name__ == "__main__":
    sys.exit(main())
