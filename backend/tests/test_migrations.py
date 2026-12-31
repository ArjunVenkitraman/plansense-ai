from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text


def test_migrations_create_every_table(engine: Engine) -> None:
    assert set(inspect(engine).get_table_names()) == {
        "alembic_version",
        "organizations",
        "users",
        "projects",
        "documents",
        "sections",
        "refresh_tokens",
        "password_resets",
        "invites",
    }


def test_models_and_migrations_describe_the_same_tables(
    engine: Engine, alembic_config: Config
) -> None:
    """Fails when someone changes a model and forgets the migration."""
    command.check(alembic_config)


def test_migrations_can_be_undone_and_applied_again(engine: Engine, alembic_config: Config) -> None:
    command.downgrade(alembic_config, "base")
    assert inspect(engine).get_table_names() == ["alembic_version"]

    command.upgrade(alembic_config, "head")
    assert "sections" in inspect(engine).get_table_names()


def test_the_account_from_before_sign_in_becomes_a_manager(
    engine: Engine, alembic_config: Config
) -> None:
    command.downgrade(alembic_config, "11040b4653ef")
    with engine.begin() as connection:
        connection.execute(
            text(
                "WITH org AS (INSERT INTO organizations (name) VALUES ('Local') RETURNING id) "
                "INSERT INTO users (org_id, email, password_hash) "
                "SELECT id, 'local@example.com', '!' FROM org"
            )
        )

    command.upgrade(alembic_config, "head")

    with engine.begin() as connection:
        assert connection.execute(text("SELECT role FROM users")).scalars().all() == ["manager"]
        connection.execute(text("DELETE FROM users"))
        connection.execute(text("DELETE FROM organizations"))
