"""
Generate parameter file from cleaned dataset
This script analyzes the cleaned promotional data and generates parameters.yml
automatically, identifying channels, target column, and ID column.
"""

import pandas as pd
import yaml
from pathlib import Path
from typing import Dict, List, Tuple


def load_cleaned_data(data_path: str = "Data/02_intermediate/cleaned_promotional_data.parquet") -> pd.DataFrame:
    """Load the cleaned promotional data"""
    df = pd.read_parquet(data_path)
    return df


def identify_id_column(df: pd.DataFrame) -> str:
    """
    Identify ID column from dataset
    Usually: npi, territory, region, state, customer_id, etc.
    """
    potential_id_cols = ['npi', 'territory', 'region', 'state', 'customer_id', 'id', 'customer_code']
    
    for col in potential_id_cols:
        if col in df.columns:
            return col
    
    # If no standard ID found, check for columns with high cardinality
    for col in df.columns:
        if df[col].dtype in ['int64', 'object'] and df[col].nunique() > 1000:
            return col
    
    return 'id'  # Default fallback


def identify_month_column(df: pd.DataFrame) -> str:
    """
    Identify date/month column from dataset
    Usually: ym_date, date, month, month_date, period, etc.
    """
    potential_month_cols = ['ym_date', 'date', 'month', 'month_date', 'period', 'month_str', 'year_month']
    
    for col in potential_month_cols:
        if col in df.columns:
            return col
    
    # Check for datetime columns
    datetime_cols = df.select_dtypes(include=['datetime64']).columns.tolist()
    if datetime_cols:
        return datetime_cols[0]
    
    return 'ym_date'  # Default fallback


def identify_target_column(df: pd.DataFrame) -> str:
    """
    Identify target column (usually sales, revenue, conversions, etc.)
    """
    potential_target_cols = ['sales', 'revenue', 'conversions', 'units', 'transactions', 'sales_amount']
    
    for col in potential_target_cols:
        if col in df.columns:
            return col
    
    return 'sales'  # Default fallback


def identify_promotional_channels(
    df: pd.DataFrame,
    id_col: str,
    month_col: str,
    target_col: str
) -> List[str]:
    """
    Identify promotional channel columns from dataset
    Rules:
    - Must be numeric (int or float)
    - Exclude ID, date, and target columns
    - Exclude 'reach' and text columns
    - Must have some variation (not all zeros/same value)
    """
    exclude_keywords = ['reach', 'amount_spent', 'date', 'time', 'id', 'npi', 'customer', 'territory', 'region']
    
    numeric_cols = df.select_dtypes(include=['int64', 'float64']).columns.tolist()
    
    channels = []
    for col in numeric_cols:
        # Skip excluded columns
        if col in [id_col, month_col, target_col]:
            continue
        
        # Skip if column name contains excluded keywords
        if any(keyword in col.lower() for keyword in exclude_keywords):
            continue
        
        # Skip if column has zero variance (all same value)
        if df[col].nunique() <= 1:
            continue
        
        # Check if column has actual data (not all zeros or nulls)
        if df[col].sum() > 0 or df[col].mean() > 0:
            channels.append(col)
    
    # Sort for consistency
    channels.sort()
    return channels


def get_channel_statistics(df: pd.DataFrame, channels: List[str]) -> Dict:
    """Get statistics for each channel"""
    stats = {}
    for channel in channels:
        stats[channel] = {
            'total': float(df[channel].sum()),
            'mean': float(df[channel].mean()),
            'max': float(df[channel].max()),
            'min': float(df[channel].min()),
            'std': float(df[channel].std()),
            'non_zero_count': int((df[channel] > 0).sum())
        }
    return stats


def generate_parameters(data_path: str = "Data/02_intermediate/cleaned_promotional_data.parquet") -> Dict:
    """
    Generate complete parameters dictionary from cleaned data
    """
    print("📊 Loading cleaned data...")
    df = load_cleaned_data(data_path)
    
    print(f"✅ Dataset loaded: {df.shape[0]} rows × {df.shape[1]} columns")
    print(f"\nColumns in dataset: {', '.join(df.columns.tolist())}")
    
    # Identify key columns
    print("\n🔍 Identifying columns...")
    id_col = identify_id_column(df)
    month_col = identify_month_column(df)
    target_col = identify_target_column(df)
    
    print(f"  ✓ ID Column: {id_col}")
    print(f"  ✓ Month Column: {month_col}")
    print(f"  ✓ Target Column: {target_col}")
    
    # Identify promotional channels
    print("\n🎯 Identifying promotional channels...")
    channels = identify_promotional_channels(df, id_col, month_col, target_col)
    
    print(f"  ✓ Found {len(channels)} promotional channels:")
    for i, channel in enumerate(channels, 1):
        print(f"    {i}. {channel}")
    
    # Get channel statistics
    print("\n📈 Collecting channel statistics...")
    channel_stats = get_channel_statistics(df, channels)
    
    # Generate parameters
    parameters = {
        # Adstock parameters (default: 0.5 for all channels)
        'adstock_lambda': {channel: 0.5 for channel in channels},
        
        # Promo cost assumptions (default: 1.0 - adjust based on your needs)
        'promo_cost_assumptions': {channel: 1.0 for channel in channels},
        
        # Saturation parameters (default: 0.7 for all channels)
        'saturation_alpha': {channel: 0.7 for channel in channels},
        
        # Channel columns
        'channel_cols': channels,
        
        # Target column (what you're trying to predict/optimize)
        'target_col': target_col,
        
        # ID column (for grouping/territory)
        'ID_column': id_col,
        
        # Month/Date column
        'month_column': month_col,
        
        # Model features (empty - user can configure)
        'model_features': [],
        
        # Time split (optional - for train/test split)
        'time_split': '2025-02-01',
    }
    
    # Add metadata
    metadata = {
        'generated_at': pd.Timestamp.now().isoformat(),
        'dataset_shape': f"{df.shape[0]} rows × {df.shape[1]} columns",
        'dataset_path': data_path,
        'channel_statistics': channel_stats,
    }
    
    return parameters, metadata


def print_parameters_summary(parameters: Dict, metadata: Dict):
    """Print a formatted summary of generated parameters"""
    print("\n" + "="*80)
    print("📋 GENERATED PARAMETERS SUMMARY")
    print("="*80)
    
    print(f"\n📊 Dataset Info:")
    print(f"   Shape: {metadata['dataset_shape']}")
    print(f"   Path: {metadata['dataset_path']}")
    print(f"   Generated: {metadata['generated_at']}")
    
    print(f"\n🎯 Configuration:")
    print(f"   Target Column: {parameters['target_col']}")
    print(f"   ID Column: {parameters['ID_column']}")
    print(f"   Month Column: {parameters['month_column']}")
    
    print(f"\n📢 Promotional Channels ({len(parameters['channel_cols'])}):")
    for i, channel in enumerate(parameters['channel_cols'], 1):
        stats = metadata['channel_statistics'][channel]
        print(f"   {i}. {channel:40s} | Total: {stats['total']:15,.0f} | Mean: {stats['mean']:10,.2f} | Non-zero: {stats['non_zero_count']:6,}")
    
    print(f"\n⚙️  Model Parameters:")
    print(f"   Adstock Lambda (default): 0.5")
    print(f"   Saturation Alpha (default): 0.7")
    print(f"   Promo Cost Assumptions (default): 1.0")
    print(f"   Time Split: {parameters['time_split']}")
    
    print("\n" + "="*80)


def save_parameters_to_yaml(parameters: Dict, output_path: str = "conf/base/parameters.yml"):
    """Save parameters to YAML file"""
    # Remove metadata from parameters before saving
    parameters_clean = {k: v for k, v in parameters.items() if k != 'metadata'}
    
    with open(output_path, 'w') as f:
        yaml.dump(parameters_clean, f, default_flow_style=False, sort_keys=False)
    
    print(f"\n✅ Parameters saved to: {output_path}")


# ============================================================================
# MAIN EXECUTION
# ============================================================================

if __name__ == "__main__":
    print("\n" + "="*80)
    print("🚀 PARAMETER GENERATION FROM DATASET")
    print("="*80)
    
    # Generate parameters
    parameters, metadata = generate_parameters()
    
    # Print summary
    print_parameters_summary(parameters, metadata)
    
    # Option to save (uncomment to actually save)
    print("\n💡 To save these parameters to YAML, uncomment the line below:")
    print("   save_parameters_to_yaml(parameters)")
    
    # Print YAML output for review
    print("\n📝 YAML Output (ready to copy to conf/base/parameters.yml):")
    print("\n" + "="*80)
    print(yaml.dump(parameters, default_flow_style=False, sort_keys=False))
    print("="*80)
