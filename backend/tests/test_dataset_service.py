import pandas as pd

from app.services.dataset_service import calculate_analytics, infer_mapping, validate_dataframe


def sample_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": ["2026-01-01", "2026-01-02", "2026-02-01"],
            "product_name": ["Coffee A", "Coffee B", "Coffee A"],
            "quantity": [2, 1, 3],
            "unit_price": [100, 200, 100],
            "total_amount": [200, 200, 300],
        }
    )


def test_infer_mapping_uses_common_column_names():
    mapping = infer_mapping(list(sample_frame().columns))
    assert mapping["transaction_date"] == "date"
    assert mapping["product_name"] == "product_name"
    assert mapping["quantity"] == "quantity"


def test_validate_dataframe_accepts_valid_sales_rows():
    df = sample_frame()
    mapping = infer_mapping(list(df.columns))
    result = validate_dataframe(df, mapping)
    assert result["is_valid"] is True
    assert result["valid_rows"] == 3
    assert result["invalid_rows"] == 0


def test_calculate_analytics_uses_numeric_dataset_values():
    df = sample_frame()
    mapping = infer_mapping(list(df.columns))
    result = calculate_analytics(df, mapping)
    assert result["total_revenue"] == 700.0
    assert result["units_sold"] == 6.0
    assert result["transactions"] == 3
    assert result["unique_products"] == 2
    assert result["top_products"][0]["product"] == "Coffee A"
