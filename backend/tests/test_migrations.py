from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect


def test_migrations_create_the_foundation_tables(engine: Engine) -> None:
    assert set(inspect(engine).get_table_names()) == {
        "alembic_version",
        "organizations",
        "users",
        "projects",
        "documents",
        "sections",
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
