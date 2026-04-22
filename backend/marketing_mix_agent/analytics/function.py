import pandas as pd

from analytics.schema_manager import ColumnSchemaManager


############################################################
# METADATA RETRIEVAL
############################################################

def get_channels(df: pd.DataFrame) -> list:
    """
    Get list of valid channels from the dataframe.
    Returns sorted list of unique channel values, excluding technical model components.
    """
    if "Channels" not in df.columns:
        return []
    # Exclude technical model components (lag effects) from user-facing channels
    channels = [ch for ch in df["Channels"].dropna().unique().tolist() 
                if "lag" not in str(ch).lower()]
    return sorted(channels)


def get_segments(df: pd.DataFrame) -> list:
    """
    Get list of valid segments from the dataframe.
    Returns sorted list of unique segment values.
    """
    if "Segments" not in df.columns:
        return []
    return sorted(df["Segments"].dropna().unique().tolist())


def get_valid_dimensions(df: pd.DataFrame) -> dict:
    """
    Get all valid dimension values (channels, segments, etc.).
    Returns dict with dimension names as keys and lists of values as values.
    """
    return {
        "channels": get_channels(df),
        "segments": get_segments(df)
    }


############################################################
# DATA LOADING
############################################################

def load_mmx_data(file_path: str) -> pd.DataFrame:
    """
    Load MMX dataset and clean numeric columns dynamically.
    Automatically detects numeric columns from schema config.
    """

    df = pd.read_csv(file_path)
    
    # Clean numeric columns BEFORE renaming (to catch "Scenario Spend")
    df = ColumnSchemaManager.clean_numeric_columns(df)
    
    # Then normalize column names for consistency
    df = ColumnSchemaManager.normalize_column_names(df)

    return df


############################################################
# FILTERING
############################################################

def filter_data(df, segments=None, channels=None):

    if segments is not None:
        df = df[df["Segments"].isin(segments if isinstance(segments, list) else [segments])]

    if channels is not None:
        df = df[df["Channels"].isin(channels if isinstance(channels, list) else [channels])]

    return df


############################################################
# GENERIC METRIC COMPARISON
############################################################

def compare_metric(
    df,
    metric,
    dimension="Channels",
    segments=None,
    channels=None,
    agg=None,
    top_n=None,
    sort_by="scenario"
):

    """
    Generic comparison of historical vs scenario metrics.
    
    Args:
        agg: Aggregation method ('sum', 'mean', 'max', etc.). Must be explicitly specified.
             Use 'sum' for totals, 'mean' for averages.
    """
    if agg is None:
        raise ValueError("agg parameter must be explicitly specified (e.g., 'sum', 'mean')")

    df = filter_data(df, segments, channels)

    hist_col = f"Historical {metric}"
    scen_col = f"Scenario {metric}"

    if isinstance(dimension, str):
        dimension = [dimension]

    result = df.groupby(dimension).agg(
        historical=(hist_col, agg),
        scenario=(scen_col, agg)
    ).reset_index()

    result["change"] = result["scenario"] - result["historical"]

    result["change_pct"] = (result["change"] / result["historical"]) * 100

    result = result.sort_values(sort_by, ascending=False)

    if top_n:
        result = result.head(top_n)

    return result


############################################################
# SALES ANALYSIS
############################################################

def sales_analysis(
    df,
    dimension="Channels",
    segments=None,
    channels=None,
    agg="sum",
    top_n=None
):
    """
    Compare historical vs scenario sales by dimension.
    
    Args:
        agg: Aggregation method. Use 'sum' for total sales, 'mean' for average sales per record.
    """
    return compare_metric(
        df,
        metric="Sales",
        dimension=dimension,
        segments=segments,
        channels=channels,
        agg=agg,
        top_n=top_n,
        sort_by="scenario"
    )


############################################################
# SPEND ANALYSIS
############################################################

def spend_analysis(
    df,
    dimension="Channels",
    segments=None,
    channels=None,
    agg="sum",
    top_n=None
):
    """
    Compare historical vs scenario spend by dimension.
    
    Args:
        agg: Aggregation method. Use 'sum' for total spend, 'mean' for average spend per record.
    """
    return compare_metric(
        df,
        metric="Spends",
        dimension=dimension,
        segments=segments,
        channels=channels,
        agg=agg,
        top_n=top_n,
        sort_by="change"
    )


############################################################
# ROI ANALYSIS
############################################################

def roi_analysis(
    df,
    dimension="Channels",
    segments=None,
    channels=None,
    agg="mean",
    top_n=None
):
    """
    Compare historical vs scenario ROI by dimension.
    
    Args:
        agg: Aggregation method. Use 'mean' to average ROI across records (recommended for ratios).
    """
    return compare_metric(
        df,
        metric="ROI",
        dimension=dimension,
        segments=segments,
        channels=channels,
        agg=agg,
        top_n=top_n
    )


############################################################
# MROI ANALYSIS
############################################################

def mroi_analysis(
    df,
    dimension="Channels",
    segments=None,
    channels=None,
    agg="mean",
    top_n=None
):
    """
    Compare historical vs scenario MROI by dimension.
    
    Args:
        agg: Aggregation method. Use 'mean' to average MROI across records (recommended for ratios).
    """
    return compare_metric(
        df,
        metric="MROI",
        dimension=dimension,
        segments=segments,
        channels=channels,
        agg=agg,
        top_n=top_n
    )


############################################################
# WEIGHTED MROI ANALYSIS (Aggregated: Weighted by Spend)
############################################################

def mroi_aggregated_weighted(
    df,
    dimension="Channels",
    segments=None,
    channels=None,
    top_n=None
):
    """
    Calculate WEIGHTED channel-level MROI by aggregating across all segments,
    using spend as weight. This calculates:
    
    Weighted MROI = SUM(MROI * Spend) / SUM(Spend)
    
    This is the correct approach when comparing MROI across different dimensions,
    as it weights each MROI by the corresponding spend volume.
    
    Args:
        dimension: Grouping axis ('Channels', 'Segments', or both).
        segments: Filter to specific segments, or None for all.
        channels: Filter to specific channels, or None for all.
        top_n: Return only top N results by historical weighted MROI.
    
    Returns:
        DataFrame with columns [dimension, historical_spend, historical_mroi_weighted,
        scenario_spend, scenario_mroi_weighted, mroi_change, mroi_change_pct]
    """
    
    df = filter_data(df, segments, channels)
    
    if isinstance(dimension, str):
        dimension = [dimension]
    
    # Calculate weighted MROI for each group with 10^-6 conversion factor
    conversion_factor = 1e-6  # 10^-6
    
    def calculate_weighted_mroi_historical(group):
        spend = group["Historical Spends"]
        mroi = group["Historical MROI"]
        numerator = (mroi * conversion_factor * spend).sum()
        denominator = (conversion_factor * spend).sum()
        if denominator == 0:
            return 0
        return numerator / denominator
    
    def calculate_weighted_mroi_scenario(group):
        spend = group["Scenario Spends"]
        mroi = group["Scenario MROI"]
        numerator = (mroi * conversion_factor * spend).sum()
        denominator = (conversion_factor * spend).sum()
        if denominator == 0:
            return 0
        return numerator / denominator
    
    # Group and calculate totals
    result = df.groupby(dimension).agg(
        historical_spend=("Historical Spends", "sum"),
        scenario_spend=("Scenario Spends", "sum")
    ).reset_index()
    
    # Calculate weighted MROIs manually for each dimension
    weighted_mroi_hist = []
    weighted_mroi_scen = []
    
    for idx, row in result.iterrows():
        # Get rows for this dimension
        dim_dict = {dim: row[dim] for dim in dimension}
        mask = pd.Series([True] * len(df))
        for dim, val in dim_dict.items():
            mask &= (df[dim] == val)
        
        group = df[mask]
        
        hist_mroi = calculate_weighted_mroi_historical(group)
        scen_mroi = calculate_weighted_mroi_scenario(group)
        
        weighted_mroi_hist.append(hist_mroi)
        weighted_mroi_scen.append(scen_mroi)
    
    result["historical_mroi_weighted"] = weighted_mroi_hist
    result["scenario_mroi_weighted"] = weighted_mroi_scen
    
    # Calculate change
    result["mroi_change"] = result["scenario_mroi_weighted"] - result["historical_mroi_weighted"]
    result["mroi_change_pct"] = (result["mroi_change"] / result["historical_mroi_weighted"]) * 100
    
    result = result.sort_values("historical_mroi_weighted", ascending=False)
    
    if top_n:
        result = result.head(top_n)
    
    return result


############################################################
# AGGREGATED ROI ANALYSIS (True ROI: Total Sales / Total Spend)
############################################################

def roi_aggregated(
    df,
    dimension="Channels",
    segments=None,
    channels=None,
    top_n=None
):
    """
    Calculate TRUE channel-level ROI by aggregating spend and sales across all segments,
    then computing ROI = total_sales / total_spend for each dimension.
    
    This is the correct approach when comparing across segments, as it avoids
    the mathematical incorrectness of averaging pre-calculated ROI values.
    
    Args:
        dimension: Grouping axis ('Channels', 'Segments', or both).
        segments: Filter to specific segments, or None for all.
        channels: Filter to specific channels, or None for all.
        top_n: Return only top N results by historical ROI.
    
    Returns:
        DataFrame with columns [dimension, historical_spend, historical_sales, 
        historical_roi, scenario_spend, scenario_sales, scenario_roi]
    """
    
    df = filter_data(df, segments, channels)
    
    if isinstance(dimension, str):
        dimension = [dimension]
    
    # Aggregate spend and sales by dimension
    result = df.groupby(dimension).agg(
        historical_spend=("Historical Spends", "sum"),
        historical_sales=("Historical Sales", "sum"),
        scenario_spend=("Scenario Spends", "sum"),
        scenario_sales=("Scenario Sales", "sum")
    ).reset_index()
    
    # Calculate ROI = Sales / Spend
    result["historical_roi"] = result["historical_sales"] / result["historical_spend"]
    result["scenario_roi"] = result["scenario_sales"] / result["scenario_spend"]
    
    # Calculate change
    result["roi_change"] = result["scenario_roi"] - result["historical_roi"]
    result["roi_change_pct"] = (result["roi_change"] / result["historical_roi"]) * 100
    
    result = result.sort_values("historical_roi", ascending=False)
    
    if top_n:
        result = result.head(top_n)
    
    return result


############################################################
# INCREMENTAL SALES CONTRIBUTION
############################################################

def incremental_sales_contribution(
    df,
    dimension="Channels",
    segments=None,
    channels=None
):

    df = filter_data(df, segments, channels)

    if isinstance(dimension, str):
        dimension = [dimension]

    df["incremental_sales"] = df["Scenario Sales"] - df["Historical Sales"]

    result = df.groupby(dimension)["incremental_sales"].sum().reset_index()

    total_sales = result["incremental_sales"].sum()

    result["contribution_pct"] = (result["incremental_sales"] / total_sales) * 100

    return result.sort_values("incremental_sales", ascending=False)


############################################################
# TOTAL SALES IMPACT
############################################################

def total_sales_impact(df, segments=None, channels=None, agg="sum"):
    """
    Calculate total sales impact between historical and scenario.
    
    Args:
        agg: Aggregation method. Use 'sum' for total sales, 'mean' for average sales per record.
    """
    df = filter_data(df, segments, channels)

    hist_sales = df["Historical Sales"].agg(agg)
    scen_sales = df["Scenario Sales"].agg(agg)

    incremental = scen_sales - hist_sales

    pct = (incremental / hist_sales) * 100

    return {
        "historical_sales": hist_sales,
        "scenario_sales": scen_sales,
        "incremental_sales": incremental,
        "incremental_sales_pct": pct
    }


############################################################
# INVESTMENT RECOMMENDATION
############################################################

def investment_recommendation(
    df,
    dimension="Channels",
    segments=None
):

    df = filter_data(df, segments)

    if isinstance(dimension, str):
        dimension = [dimension]

    result = df.groupby(dimension).agg(
        historical_mroi=("Historical MROI", "mean"),
        scenario_mroi=("Scenario MROI", "mean")
    ).reset_index()

    result["mroi_change"] = result["scenario_mroi"] - result["historical_mroi"]

    result["recommendation"] = result["mroi_change"].apply(
        lambda x: "Increase Investment" if x > 0 else "Reduce Spend"
    )

    return result.sort_values("scenario_mroi", ascending=False)


############################################################
# SEGMENT SUMMARY (historical + scenario spend & sales)
############################################################

def segment_summary(
    df,
    segments=None,
    channels=None
):
    """
    Return total historical and scenario spend + sales for an optional
    segment / channel filter.  Handles questions like:
      "What is the total historical spend and sales for the National segment?"
    """

    df = filter_data(df, segments, channels)

    return {
        "total_historical_spend": df["Historical Spends"].sum(),
        "total_historical_sales": df["Historical Sales"].sum(),
        "total_scenario_spend":   df["Scenario Spends"].sum(),
        "total_scenario_sales":   df["Scenario Sales"].sum(),
    }


############################################################
# TOP DRIVERS
############################################################

def top_incremental_drivers(
    df,
    dimension=["Segments", "Channels"],
    top_n=5
):

    df["incremental_sales"] = df["Scenario Sales"] - df["Historical Sales"]

    result = df.groupby(dimension)["incremental_sales"].sum().reset_index()

    return result.sort_values("incremental_sales", ascending=False).head(top_n)


############################################################
# SEGMENT & CHANNEL DETAIL QUERY
############################################################

def segment_channel_details(
    df,
    segment: str = None,
    channel: str = None
):
    """
    Retrieve detailed metrics for a specific segment-channel combination.
    
    Examples:
        - Historical spend for segment "High" and channel "Calls"
        - Sales performance for segment "Medium" and channel "Email"
        - ROI comparison for segment "Low" and channel "Digital"
    
    Args:
        segment: The segment name (e.g., "High", "Medium", "Low")
        channel: The channel name (e.g., "Calls", "Email", "Ads", "Webinar", etc.)
    
    Returns:
        DataFrame with one row containing all metrics for the specified combination,
        or all available data if segment/channel not specified.
        
        Columns include:
        - Segment, Channel (dimensions)
        - Historical Spends, Historical Sales, Historical ROI, Historical MROI
        - Scenario Spend, Scenario Sales, Scenario ROI, Scenario MROI
        - Abs Impact, Impact %
    """
    result = df
    
    # Filter by segment if provided
    if segment is not None:
        result = result[result["Segments"].str.lower() == segment.lower()]
    
    # Filter by channel if provided
    if channel is not None:
        result = result[result["Channels"].str.lower() == channel.lower()]
    
    # If no results found, provide helpful feedback
    if result.empty:
        return pd.DataFrame({
            "error": ["No data found for the specified segment and channel combination."],
            "available_segments": [", ".join(df["Segments"].unique())],
            "available_channels": [", ".join(df["Channels"].unique())]
        })
    
    # Return all columns for matching rows
    return result