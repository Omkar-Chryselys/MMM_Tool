"""
Generate parameters.yml from a raw dataset file
This script:
1. Loads raw CSV file
2. Standardizes column names
3. Identifies key columns (ID, month, target)
4. Identifies promotional channels
5. Generates complete parameters.yml matching the current format
"""

import pandas as pd
import yaml
from pathlib import Path
from typing import Dict, List, Tuple


def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize column names to lowercase with underscores"""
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


def load_and_standardize_raw_data(raw_file_path: str) -> pd.DataFrame:
    """Load raw CSV and standardize column names"""
    print(f"📂 Loading raw file: {raw_file_path}")
    df = pd.read_csv(raw_file_path)
    
    print(f"✅ Loaded: {df.shape[0]} rows × {df.shape[1]} columns")
    print(f"\n📝 Original columns:")
    for i, col in enumerate(df.columns, 1):
        print(f"   {i}. {col}")
    
    # Standardize columns
    print(f"\n🔄 Standardizing column names...")
    df = _standardize_columns(df)
    
    print(f"\n✅ Standardized columns:")
    for i, col in enumerate(df.columns, 1):
        print(f"   {i}. {col}")
    
    return df


def identify_columns(df: pd.DataFrame) -> Tuple[str, str, str]:
    """
    Identify ID, month, and target columns
    """
    # ID column candidates
    id_candidates = ['npi', 'territory', 'region', 'state', 'customer_id', 'id', 'customer_code']
    id_col = next((col for col in id_candidates if col in df.columns), 'npi')
    
    # Month column candidates
    month_candidates = ['ym_date', 'date', 'month', 'month_date', 'period', 'month_str', 'year_month']
    month_col = next((col for col in month_candidates if col in df.columns), 'ym_date')
    
    # Target column candidates (sales/revenue)
    target_candidates = ['sales', 'revenue', 'conversions', 'units', 'transactions', 'sales_amount']
    target_col = next((col for col in target_candidates if col in df.columns), 'sales')
    
    return id_col, month_col, target_col


def identify_promotional_channels(
    df: pd.DataFrame,
    id_col: str,
    month_col: str,
    target_col: str
) -> List[str]:
    """
    Identify promotional channel columns
    Rules:
    - Must be numeric
    - Exclude ID, date, target columns
    - Exclude common non-promotional columns
    - Must have variation (not all zeros)
    """
    exclude_keywords = ['reach', 'amount_spent', 'date', 'time', 'id', 'npi', 'customer', 'territory', 'region']
    exclude_cols = [id_col, month_col, target_col]
    
    numeric_cols = df.select_dtypes(include=['int64', 'float64']).columns.tolist()
    
    channels = []
    for col in numeric_cols:
        # Skip excluded columns
        if col in exclude_cols:
            continue
        
        # Skip if column name contains excluded keywords
        if any(keyword in col.lower() for keyword in exclude_keywords):
            continue
        
        # Skip if no variance
        if df[col].nunique() <= 1:
            continue
        
        # Check if has data
        if df[col].sum() > 0 or df[col].mean() > 0:
            channels.append(col)
    
    channels.sort()
    return channels


def generate_parameters_yaml(
    raw_file_path: str,
    output_path: str = "conf/base/parameters_auto.yml"
) -> Dict:
    """
    Generate complete parameters YAML from raw dataset
    """
    print("\n" + "="*80)
    print("🚀 GENERATING PARAMETERS FROM RAW DATASET")
    print("="*80)
    
    # Load and standardize data
    df = load_and_standardize_raw_data(raw_file_path)
    
    # Identify key columns
    print("\n🔍 Identifying columns...")
    id_col, month_col, target_col = identify_columns(df)
    print(f"   ✓ ID Column: {id_col}")
    print(f"   ✓ Month Column: {month_col}")
    print(f"   ✓ Target Column: {target_col}")
    
    # Identify promotional channels
    print("\n🎯 Identifying promotional channels...")
    channels = identify_promotional_channels(df, id_col, month_col, target_col)
    print(f"   ✓ Found {len(channels)} channels:")
    for i, channel in enumerate(channels, 1):
        total = df[channel].sum()
        non_zero = (df[channel] > 0).sum()
        print(f"     {i}. {channel:40s} (Total: {total:15,.0f}, Non-zero: {non_zero:6,})")
    
    # Generate parameters dictionary
    parameters = {
        # Adstock parameters (decay effect over time)
        'adstock_lambda': {channel: 0.5 for channel in channels},
        
        # Promo cost assumptions (cost per unit for each channel)
        'promo_cost_assumptions': {channel: 1.0 for channel in channels},
        
        # Saturation parameters (diminishing returns)
        'saturation_alpha': {channel: 0.7 for channel in channels},
        
        # Marketing channels list
        'channel_cols': channels,
        
        # Target variable (what we're predicting)
        'target_col': target_col,
        
        # ID column (grouping variable)
        'ID_column': id_col,
        
        # Month/Date column
        'month_column': month_col,
        
        # Model features (leave empty for user to fill)
        'model_features': [],
        
        # Time split for train/test
        'time_split': '2025-02-01',
    }
    
    print("\n" + "="*80)
    print("📋 GENERATED PARAMETERS")
    print("="*80)
    
    print(f"\n🎯 Configuration:")
    print(f"   Target Column: {parameters['target_col']}")
    print(f"   ID Column: {parameters['ID_column']}")
    print(f"   Month Column: {parameters['month_column']}")
    print(f"   Channels: {len(parameters['channel_cols'])}")
    
    print(f"\n⚙️  Model Parameters:")
    print(f"   Adstock Lambda (default): 0.5")
    print(f"   Saturation Alpha (default): 0.7")
    print(f"   Promo Cost Assumptions (default): 1.0")
    print(f"   Time Split: {parameters['time_split']}")
    
    print(f"\n📢 Channel List:")
    for i, channel in enumerate(parameters['channel_cols'], 1):
        print(f"   {i}. {channel}")
    
    print("\n" + "="*80)
    print("📝 YAML OUTPUT")
    print("="*80 + "\n")
    
    yaml_output = yaml.dump(parameters, default_flow_style=False, sort_keys=False)
    print(yaml_output)
    
    print("="*80)
    
    return parameters


def save_parameters(parameters: Dict, output_path: str):
    """Save parameters to YAML file"""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w') as f:
        yaml.dump(parameters, f, default_flow_style=False, sort_keys=False)
    
    print(f"\n✅ Parameters saved to: {output_path}")


if __name__ == "__main__":
    # Generate parameters from raw file
    raw_file = "Data/Raw/raw_file.csv"
    
    # Generate
    parameters = generate_parameters_yaml(raw_file)
    
    # Save
    print("\n💾 Ready to save? Uncomment save_parameters() below")
    print("   save_parameters(parameters, 'conf/base/parameters_auto.yml')")
    
    # UNCOMMENT TO SAVE:
    # save_parameters(parameters, 'conf/base/parameters_auto.yml')
