from sqlalchemy import create_engine, inspect

from app.main import ensure_schema_upgrades


def test_old_database_gets_missing_columns_and_is_idempotent(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, email VARCHAR(255) NOT NULL, "
            "name VARCHAR(120) NOT NULL, password_hash VARCHAR(255) NOT NULL, created_at DATETIME NOT NULL)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE datasets (id VARCHAR(36) PRIMARY KEY, filename VARCHAR(255) NOT NULL, "
            "storage_path TEXT NOT NULL, file_size INTEGER NOT NULL, file_type VARCHAR(10) NOT NULL, "
            "row_count INTEGER NOT NULL, columns_json TEXT NOT NULL, preview_json TEXT NOT NULL, "
            "auto_mapping_json TEXT NOT NULL, mapping_json TEXT NOT NULL, status VARCHAR(32) NOT NULL, "
            "created_at DATETIME NOT NULL)"
        )

    added = ensure_schema_upgrades(engine)

    assert set(added) == {"users.workspace_name", "datasets.owner_id"}
    assert "owner_id" in {column["name"] for column in inspect(engine).get_columns("datasets")}
    assert ensure_schema_upgrades(engine) == []
