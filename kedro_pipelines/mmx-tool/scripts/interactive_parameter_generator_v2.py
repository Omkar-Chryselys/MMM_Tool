#!/usr/bin/env python
"""
INTERACTIVE PARAMETER GENERATOR v2.0
=====================================
Generates parameter YAML files from raw datasets with column standardization.
Users can interactively select columns for:
- ID Column
- Month Column  
- Target Column (Sales/KPI)
- Promotional Channels
- Model Features
"""

import pandas as pd
import numpy as np
from pathlib import Path
import yaml
from typing import List, Dict, Optional
import sys


# =====================================================
# HELPER FUNCTIONS
# =====================================================

def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize column names to lowercase with underscores."""
    df = df.copy()
    df.columns = (
        df.columns
        .str.strip()
        .str.lower()
        .str.replace(" ", "_")
        .str.replace("-", "_")
        .str.replace("[", "")
        .str.replace("]", "")
        .str.replace("(", "")
        .str.replace(")", "")
    )
    return df


def load_data(file_path: str) -> pd.DataFrame:
    """Load data from CSV or Excel file."""
    file_path = Path(file_path)
    
    if not file_path.exists():
        print(f"❌ File not found: {file_path}")
        return None
    
    try:
        if file_path.suffix.lower() == '.csv':
            df = pd.read_csv(file_path)
        elif file_path.suffix.lower() in ['.xlsx', '.xls']:
            df = pd.read_excel(file_path)
        else:
            print(f"❌ Unsupported file format: {file_path.suffix}")
            return None
        
        print(f"✅ Loaded {len(df)} rows and {len(df.columns)} columns")
        return df
    except Exception as e:
        print(f"❌ Error loading file: {str(e)}")
        return None


def display_columns(df: pd.DataFrame, title: str = "Available Columns"):
    """Display columns with their data types and sample values."""
    print(f"\n{'='*80}")
    print(f"📊 {title}")
    print(f"{'='*80}")
    print(f"{'#':<3} {'Column Name':<30} {'Type':<12} {'Sample Value':<20}")
    print(f"{'-'*80}")
    
    for idx, col in enumerate(df.columns, 1):
        col_type = str(df[col].dtype)
        sample = str(df[col].iloc[0])[:20] if len(df) > 0 else "N/A"
        print(f"{idx:<3} {col:<30} {col_type:<12} {sample:<20}")


def select_single_column(df: pd.DataFrame, prompt: str, exclude_cols: List[str] = None) -> Optional[str]:
    """Let user select a single column interactively."""
    if exclude_cols is None:
        exclude_cols = []
    
    available_cols = [col for col in df.columns if col not in exclude_cols]
    
    print(f"\n{prompt}")
    for idx, col in enumerate(available_cols, 1):
        print(f"  {idx}. {col}")
    
    while True:
        try:
            choice = input(f"\nEnter number (1-{len(available_cols)}): ").strip()
            choice_idx = int(choice) - 1
            if 0 <= choice_idx < len(available_cols):
                selected = available_cols[choice_idx]
                print(f"✅ Selected: {selected}")
                return selected
            else:
                print(f"❌ Please enter a number between 1 and {len(available_cols)}")
        except ValueError:
            print(f"❌ Invalid input. Please enter a number.")


def select_multiple_columns(df: pd.DataFrame, prompt: str, exclude_cols: List[str] = None, 
                            min_selections: int = 1) -> List[str]:
    """Let user select multiple columns interactively."""
    if exclude_cols is None:
        exclude_cols = []
    
    available_cols = [col for col in df.columns if col not in exclude_cols]
    selected_cols = []
    
    print(f"\n{prompt}")
    print(f"(Select multiple columns, enter numbers separated by commas)")
    print()
    
    for idx, col in enumerate(available_cols, 1):
        print(f"  {idx}. {col}")
    
    while True:
        try:
            choice = input(f"\nEnter numbers (comma-separated, e.g., 1,2,3): ").strip()
            if not choice:
                if len(selected_cols) >= min_selections:
                    print(f"✅ Selected {len(selected_cols)} columns: {selected_cols}")
                    return selected_cols
                else:
                    print(f"❌ Please select at least {min_selections} column(s)")
                    continue
            
            choices = [int(x.strip()) - 1 for x in choice.split(",")]
            
            if all(0 <= c < len(available_cols) for c in choices):
                selected_cols = [available_cols[c] for c in choices]
                if len(selected_cols) < min_selections:
                    print(f"❌ Please select at least {min_selections} column(s)")
                    continue
                print(f"✅ Selected {len(selected_cols)} columns: {selected_cols}")
                return selected_cols
            else:
                print(f"❌ Please enter valid numbers between 1 and {len(available_cols)}")
        except ValueError:
            print(f"❌ Invalid input. Please enter comma-separated numbers (e.g., 1,2,3)")


def identify_numeric_columns(df: pd.DataFrame) -> List[str]:
    """Identify likely numeric/promotional columns."""
    promo_keywords = [
        "sales", "call", "impression", "click", "spend", "amount", 
        "trx", "email", "digital", "units", "rx"
    ]
    return [
        col for col in df.columns
        if any(k in col.lower() for k in promo_keywords) and df[col].dtype in ['int64', 'float64']
    ]


def identify_date_columns(df: pd.DataFrame) -> List[str]:
    """Identify likely date/month columns."""
    date_keywords = ["date", "month", "ym", "time", "period"]
    date_cols = []
    
    for col in df.columns:
        if any(k in col.lower() for k in date_keywords):
            date_cols.append(col)
    
    return date_cols


def identify_id_columns(df: pd.DataFrame) -> List[str]:
    """Identify likely ID columns."""
    id_keywords = ["id", "npi", "territory", "code", "identifier"]
    return [
        col for col in df.columns
        if any(k in col.lower() for k in id_keywords)
    ]


def generate_parameter_dict(config: Dict) -> Dict:
    """Generate the complete parameter dictionary."""
    
    # Get channel costs from user
    print("\n" + "="*80)
    print("💰 COST ASSUMPTIONS")
    print("="*80)
    print("Enter cost multiplier for each promotional channel (press Enter for default: 1.0)")
    
    promo_cost_assumptions = {}
    for channel in config['channel_cols']:
        while True:
            try:
                cost_input = input(f"  Cost multiplier for '{channel}' [default: 1.0]: ").strip()
                cost = float(cost_input) if cost_input else 1.0
                promo_cost_assumptions[channel] = cost
                break
            except ValueError:
                print(f"  ❌ Invalid input. Please enter a number.")
    
    config['promo_cost_assumptions'] = promo_cost_assumptions
    
    # Get adstock parameters
    print("\n" + "="*80)
    print("📈 ADSTOCK PARAMETERS (Decay Rate: 0-1)")
    print("="*80)
    print("Enter adstock decay rate for each channel (press Enter for default: 0.5)")
    print("Higher values = longer memory effect")
    
    adstock_lambda = {}
    for channel in config['channel_cols']:
        while True:
            try:
                adstock_input = input(f"  Adstock for '{channel}' [default: 0.5]: ").strip()
                adstock = float(adstock_input) if adstock_input else 0.5
                if 0 <= adstock <= 1:
                    adstock_lambda[channel] = adstock
                    break
                else:
                    print(f"  ❌ Please enter a value between 0 and 1")
            except ValueError:
                print(f"  ❌ Invalid input. Please enter a number.")
    
    config['adstock_lambda'] = adstock_lambda
    
    # Get saturation parameters
    print("\n" + "="*80)
    print("🎯 SATURATION PARAMETERS (Diminishing Returns: 0-1)")
    print("="*80)
    print("Enter saturation coefficient for each channel (press Enter for default: 0.7)")
    
    saturation_alpha = {}
    for channel in config['channel_cols']:
        while True:
            try:
                sat_input = input(f"  Saturation for '{channel}' [default: 0.7]: ").strip()
                saturation = float(sat_input) if sat_input else 0.7
                if 0 <= saturation <= 1:
                    saturation_alpha[channel] = saturation
                    break
                else:
                    print(f"  ❌ Please enter a value between 0 and 1")
            except ValueError:
                print(f"  ❌ Invalid input. Please enter a number.")
    
    config['saturation_alpha'] = saturation_alpha
    
    return config


def display_summary(config: Dict):
    """Display a summary of the selected configuration."""
    print("\n" + "="*80)
    print("📋 CONFIGURATION SUMMARY")
    print("="*80)
    print(f"ID Column:              {config.get('ID_column', 'N/A')}")
    print(f"Month Column:           {config.get('month_column', 'N/A')}")
    print(f"Target Column:          {config.get('target_col', 'N/A')}")
    print(f"\nPromotion Channels ({len(config.get('channel_cols', []))} total):")
    for ch in config.get('channel_cols', []):
        print(f"  - {ch}")
    print(f"\nModel Features ({len(config.get('model_features', []))} total):")
    for feat in config.get('model_features', []):
        print(f"  - {feat}")
    print(f"\nAdditional Metrics ({len(config.get('additional_metrics', []))} total):")
    for metric in config.get('additional_metrics', []):
        print(f"  - {metric}")
    print("="*80)


def save_parameters(config: Dict, output_path: str):
    """Save configuration to YAML file."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Create YAML-friendly structure
    yaml_config = {
        '# CORE COLUMN MAPPINGS': None,
        'ID_column': config.get('ID_column'),
        'month_column': config.get('month_column'),
        'target_col': config.get('target_col'),
        'territory_column': config.get('territory_column'),
        '\n# PROMOTIONAL CHANNEL COLUMNS': None,
        'channel_cols': config.get('channel_cols', []),
        '\n# ADDITIONAL METRIC COLUMNS': None,
        'additional_metrics': config.get('additional_metrics', []),
        '\n# ADSTOCK PARAMETERS': None,
        'adstock_lambda': config.get('adstock_lambda', {}),
        '\n# COST/BUDGET ASSUMPTIONS': None,
        'promo_cost_assumptions': config.get('promo_cost_assumptions', {}),
        '\n# SATURATION PARAMETERS': None,
        'saturation_alpha': config.get('saturation_alpha', {}),
        '\n# MODEL CONFIGURATION': None,
        'model_features': config.get('model_features', []),
        'time_split': config.get('time_split', '2025-02-01'),
        '\n# DATA VALIDATION RULES': None,
        'validation_rules': {
            'min_sales': 0.0,
            'max_sales': 1000.0,
            'missing_value_threshold': 0.5,
            'negative_values_allowed': False
        },
        '\n# AGGREGATION PARAMETERS': None,
        'aggregation': {
            'period': 'monthly',
            'aggregation_method': 'sum'
        },
        '\n# DATA QUALITY FLAGS': None,
        'data_quality': {
            'remove_zero_sales_rows': False,
            'handle_missing_values': True,
            'remove_outliers': False
        }
    }
    
    # Remove None keys (for section comments in YAML)
    yaml_config = {k: v for k, v in yaml_config.items() if v is not None and not k.startswith('#')}
    
    try:
        with open(output_path, 'w') as f:
            yaml.dump(yaml_config, f, default_flow_style=False, sort_keys=False, allow_unicode=True)
        print(f"✅ Parameters saved to: {output_path}")
        return True
    except Exception as e:
        print(f"❌ Error saving parameters: {str(e)}")
        return False


# =====================================================
# MAIN INTERACTIVE PROGRAM
# =====================================================

def main():
    """Main interactive program flow."""
    print("\n" + "="*80)
    print("🚀 INTERACTIVE PARAMETER GENERATOR v2.0")
    print("="*80)
    print("Generates parameter YAML files from raw datasets with column standardization")
    
    # Step 1: Get input file
    print("\n" + "="*80)
    print("📁 STEP 1: SELECT INPUT FILE")
    print("="*80)
    
    while True:
        file_input = input("Enter path to CSV/Excel file: ").strip().strip('"')
        df = load_data(file_input)
        if df is not None:
            break
    
    # Step 2: Standardize columns
    print("\n" + "="*80)
    print("🔄 STEP 2: STANDARDIZING COLUMN NAMES")
    print("="*80)
    print("Applying standardization rules:")
    print("  • Convert to lowercase")
    print("  • Replace spaces with underscores")
    print("  • Replace dashes with underscores")
    print("  • Remove brackets and parentheses")
    
    df = _standardize_columns(df)
    print("\n✅ Column names standardized!")
    display_columns(df, "Standardized Columns")
    
    # Step 3: Identify and select key columns
    print("\n" + "="*80)
    print("🔍 STEP 3: SELECT KEY COLUMNS")
    print("="*80)
    
    config = {}
    
    # Suggest ID column
    id_suggestions = identify_id_columns(df)
    if id_suggestions:
        print(f"\n💡 Suggested ID columns: {', '.join(id_suggestions)}")
    config['ID_column'] = select_single_column(
        df, 
        "Select ID Column (unique identifier for each record):"
    )
    
    # Suggest date column
    date_suggestions = identify_date_columns(df)
    if date_suggestions:
        print(f"\n💡 Suggested Month columns: {', '.join(date_suggestions)}")
    config['month_column'] = select_single_column(
        df, 
        "Select Month Column (time period identifier):",
        exclude_cols=[config['ID_column']]
    )
    
    # Select target column
    config['target_col'] = select_single_column(
        df,
        "Select Target Column (KPI/Sales metric):",
        exclude_cols=[config['ID_column'], config['month_column']]
    )
    
    # Select promotional channels
    numeric_suggestions = identify_numeric_columns(df)
    numeric_suggestions = [c for c in numeric_suggestions if c not in [config['ID_column'], config['month_column'], config['target_col']]]
    if numeric_suggestions:
        print(f"\n💡 Suggested Promotional Channels: {', '.join(numeric_suggestions[:5])}")
    
    config['channel_cols'] = select_multiple_columns(
        df,
        "Select Promotional Channel Columns:",
        exclude_cols=[config['ID_column'], config['month_column'], config['target_col']],
        min_selections=1
    )
    
    # Select additional metrics
    remaining_cols = [c for c in df.columns if c not in [config['ID_column'], config['month_column'], config['target_col']] + config['channel_cols']]
    if remaining_cols:
        print(f"\n(Optional) Select Additional Metric Columns:")
        print("(Leave empty to skip)")
        config['additional_metrics'] = select_multiple_columns(
            df,
            "Additional Metrics (if any):",
            exclude_cols=[config['ID_column'], config['month_column'], config['target_col']] + config['channel_cols'],
            min_selections=0
        )
    else:
        config['additional_metrics'] = []
    
    # Select model features
    print("\n" + "="*80)
    print("🧠 STEP 4: MODEL FEATURES")
    print("="*80)
    
    feature_suggestions = [f"{ch}_adstock" for ch in config['channel_cols']]
    print(f"\n💡 Suggested Features (adstocked channels):\n{', '.join(feature_suggestions)}")
    
    use_suggestions = input("\nUse suggested features? (y/n) [default: y]: ").strip().lower()
    if use_suggestions != 'n':
        config['model_features'] = feature_suggestions
    else:
        config['model_features'] = select_multiple_columns(
            df,
            "Select Model Features:",
            min_selections=1
        )
    
    # Step 5: Generate advanced parameters
    config = generate_parameter_dict(config)
    
    # Display summary
    display_summary(config)
    
    # Step 6: Save parameters
    print("\n" + "="*80)
    print("💾 STEP 5: SAVE CONFIGURATION")
    print("="*80)
    
    default_output = Path("conf") / "base" / f"parameters_{Path(file_input).stem}.yml"
    output_path = input(f"Enter output path [default: {default_output}]: ").strip().strip('"')
    if not output_path:
        output_path = default_output
    
    if save_parameters(config, output_path):
        print("\n✅ Parameter generation completed successfully!")
        print(f"📄 Configuration saved to: {output_path}")
    else:
        print("\n❌ Failed to save parameters")
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Program interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Unexpected error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
