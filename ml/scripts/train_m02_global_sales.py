import argparse

import sys
from pathlib import Path


# ---------------------------------------------------------
# Add backend root folder to Python path
# ---------------------------------------------------------

BACKEND_DIR = Path(__file__).resolve().parent.parent

if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))


# ---------------------------------------------------------
# SMEGROW ML imports
# ---------------------------------------------------------

from ml.models.forecasting.m01_temporal_context.service import TemporalEventService

from ml.models.forecasting.m02_global_sales_baseline.loader import (
    load_external_sales,
)

from ml.models.forecasting.m02_global_sales_baseline.trainer import (
    GlobalSalesTrainer,
)


# ---------------------------------------------------------
# Main training function
# ---------------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="Train SMEGROW Model 2 - Global Sales Pattern Model"
    )

    parser.add_argument(
        "--file",
        required=True,
        help="Path to the global sales training dataset",
    )

    parser.add_argument(
        "--sheet",
        default=None,
        help="Excel sheet name. Not required for CSV files.",
    )

    args = parser.parse_args()

    print()
    print("=" * 60)
    print("SMEGROW MODEL 2 TRAINING")
    print("=" * 60)

    print()
    print(f"Dataset: {args.file}")

    if args.sheet:
        print(f"Sheet: {args.sheet}")

    print()
    print("Loading dataset...")

    # -----------------------------------------------------
    # Load external historical sales dataset
    # -----------------------------------------------------

    df = load_external_sales(
        file_path=args.file,
        sheet_name=args.sheet, # type: ignore
    )

    if df is None:
        raise ValueError(
            "Dataset loader returned None."
        )

    if df.empty:
        raise ValueError(
            "Training dataset is empty."
        )

    print(
        f"Dataset loaded successfully: {len(df):,} rows"
    )

    print()
    print("Columns:")

    for column in df.columns:
        print(f" - {column}")

    # -----------------------------------------------------
    # Load Model 1
    # -----------------------------------------------------

    print()
    print("Loading Model 1 - Temporal Event Context...")

    temporal_service = TemporalEventService()

    print("Model 1 loaded successfully.")

    # -----------------------------------------------------
    # Create Model 2 trainer
    # -----------------------------------------------------

    trainer = GlobalSalesTrainer(
        temporal_service=temporal_service
    )

    # -----------------------------------------------------
    # Train Model 2
    # -----------------------------------------------------

    print()
    print("Training Model 2...")
    print()

    metadata = trainer.train_dataframe(
        df
    )

    # -----------------------------------------------------
    # Result
    # -----------------------------------------------------

    print()
    print("=" * 60)
    print("MODEL 2 TRAINED SUCCESSFULLY")
    print("=" * 60)

    print()

    if isinstance(metadata, dict):

        for key, value in metadata.items():
            print(f"{key}: {value}")

    else:

        print(metadata)

    print()
    print("=" * 60)


# ---------------------------------------------------------
# Script entry point
# ---------------------------------------------------------

if __name__ == "__main__":
    main()