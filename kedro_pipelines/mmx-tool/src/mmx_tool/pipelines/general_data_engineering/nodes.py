import pandas as pd
import numpy as np
from typing import Dict, Tuple
import json
from pathlib import Path
import matplotlib.pyplot as plt


# -----------------------------
# Helper functions
# -----------------------------
def _standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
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
def _standardize_string(string: str) -> str:
    string = string.strip().lower()
    string = string.replace(" ", "_").replace("-", "_")
    return string


def _identify_numeric_columns(df: pd.DataFrame) -> list:
    promo_keywords = [
        "sales", "call", "impression", "click", "spend", "amount"
    ]
    return [
        col for col in df.columns
        if any(k in col for k in promo_keywords)
    ]


# -----------------------------
# Main cleaning node
# -----------------------------
def clean_promotional_data(
    df: pd.DataFrame,
    month_col: str,
    id_col: str
) -> pd.DataFrame:
    df = df.copy()

    # Standardize column names
    df = _standardize_columns(df)
    df = df.replace(",", "", regex=True)
    # df = df.apply(
    # lambda col: pd.to_numeric(col, errors="ignore")
    # )

    # month_col = _standardize_string(month_col)
    # id_col = _standardize_string(id_col)
    # Parse month-year column
    df[month_col] = pd.to_datetime(
        df[month_col],dayfirst=True,
        errors="coerce"
    )

    # ALTERNATE APPROACH: Convert all columns (except month_col and id_col) to numeric
    # numeric_cols_to_convert = [
    #     col for col in df.columns 
    #     if col not in [month_col, id_col]
    # ]
    # numeric_cols = numeric_cols_to_convert

    # Identify numeric columns (after conversion)
    numeric_cols = _identify_numeric_columns(df)


    # Convert numerics safely
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="ignore")

    # Missing value handling
    df[numeric_cols] = df[numeric_cols].fillna(0)
    df = df.dropna(subset=[id_col, month_col])
    

    # Remove negative values (business rule)
    for col in numeric_cols:
        df[col] = df[col].clip(lower=0)

    
    return df


# -----------------------------
# Sanity checks node
# -----------------------------
def run_sanity_checks(
    df: pd.DataFrame,
    id_col: str,
    month_col: str
) -> Dict:
    report = {}
    # month_col = _standardize_string(month_col)
    # id_col = _standardize_string(id_col)

    # Duplicate check
    dup_count = df.duplicated(subset=[id_col, month_col]).sum()
    report["duplicate_rows"] = int(dup_count)

    # Negative values check
    numeric_cols = _identify_numeric_columns(df)
    negatives = {
        col: int((df[col] < 0).sum())
        for col in numeric_cols
    }
    report["negative_values"] = negatives

    # Zero sales with high promotion
    promo_cols = [c for c in numeric_cols if c != "sales"]
    if "sales" in df.columns and promo_cols:
        suspicious = df[
            (df["sales"] == 0) &
            (df[promo_cols].sum(axis=1) > 0)
        ]
        report["zero_sales_with_promo_rows"] = int(len(suspicious))

    # Date sanity
    report["min_month"] = str(df[month_col].min())
    report["max_month"] = str(df[month_col].max())

    # Basic stats
    report["row_count"] = int(len(df))
    report["unique_ids"] = int(df[id_col].nunique())

    return report


# -----------------------------
# Comprehensive EDA Function
# -----------------------------
def generate_eda_report(
    df: pd.DataFrame,
    month_col: str,
    id_col: str,
    target_col: str,
    promo_cols: list,
    promo_cost_assumptions: Dict = None,
) -> Dict:
    """
    Generate comprehensive EDA report with month-wise metrics
    
    Args:
        df: Input dataframe
        month_col: Month column name
        id_col: ID column name (e.g., territory, state)
        target_col: Target column (e.g., sales)
        promo_cols: List of promotional channel columns
        promo_cost_assumptions: Dictionary with cost multipliers for each channel
        output_path: Path to save the report
    
    Returns:
        Dictionary containing all EDA metrics and summaries
    """
    eda_report = {}
    
    # Extract month from month column
    df_copy = df.copy()
    df_copy["month"] = pd.to_datetime(df_copy[month_col], errors="coerce", dayfirst=True)
    df_copy["year"] = df_copy["month"].dt.year
    df_copy["month_str"] = df_copy["month"].dt.strftime("%Y-%m")
    
    # Default cost assumptions if not provided
    if promo_cost_assumptions is None:
        promo_cost_assumptions = {col: 1.0 for col in promo_cols}
    
    # ========== 1. SALES CHANNELS & MONTHLY SUMMARIES ==========
    eda_report["sales_summary"] = {
        "description": "Sales channels & Monthly summaries",
        "metrics": {}
    }
    
    if target_col in df.columns:
        # Monthly sales summary
        monthly_sales = df_copy.groupby("month_str")[target_col].agg(["sum", "mean", "count"]).reset_index()
        eda_report["sales_summary"]["monthly_sales"] = monthly_sales.to_dict(orient="list")
        
        # Territory/ID-wise sales summary
        if id_col in df.columns:
            territory_sales = df_copy.groupby([id_col, "month_str"])[target_col].sum().reset_index()
            eda_report["sales_summary"]["territory_wise"] = territory_sales.to_dict(orient="list")
    
    # ========== 2. DIGITAL MARKETING CHANNELS & MONTHLY SPEND SUMMARIES ==========
    eda_report["marketing_channels"] = {
        "description": "Digital marketing channels & monthly spend summaries",
        "metrics": {}
    }
    
    for promo_col in promo_cols:
        if promo_col in df.columns:
            # Monthly summary for each channel
            monthly_channel = df_copy.groupby("month_str")[promo_col].agg(["sum", "mean", "count"]).reset_index()
            eda_report["marketing_channels"][promo_col] = {
                "monthly_summary": monthly_channel.to_dict(orient="list")
            }
    
    # ========== 3. MARKETING SUMMARIES - MONTHLY CONTRIBUTION ==========
    eda_report["marketing_summaries"] = {
        "description": "Monthly contribution of each marketing channel",
        "metrics": {}
    }
    
    # Calculate monthly contribution percentage
    for promo_col in promo_cols:
        if promo_col in df.columns:
            monthly_total = df_copy.groupby("month_str")[promo_col].sum()
            total_across_months = monthly_total.sum()
            
            if total_across_months > 0:
                monthly_contribution = (monthly_total / total_across_months * 100).reset_index()
                monthly_contribution.columns = ["month", "contribution_percentage"]
                eda_report["marketing_summaries"][promo_col] = monthly_contribution.to_dict(orient="list")
    
    # ========== 4. MARKETING CHANNELS TOTAL COST BREAKDOWN (YEARLY PIE CHARTS) ==========
    eda_report["cost_breakdown"] = {
        "description": "Yearly marketing channel cost breakdown using cost assumptions",
        "metrics": {}
    }
    
    for year in df_copy["year"].dropna().unique():
        year_data = df_copy[df_copy["year"] == year]
        year_breakdown = {}
        
        for promo_col in promo_cols:
            if promo_col in year_data.columns:
                # Apply cost assumption multiplier
                cost_multiplier = promo_cost_assumptions.get(promo_col, 1.0)
                total_volume = float(year_data[promo_col].sum())
                adjusted_cost = total_volume * cost_multiplier
                year_breakdown[promo_col] = adjusted_cost
        
        if year_breakdown:
            eda_report["cost_breakdown"][f"year_{int(year)}"] = year_breakdown
    
    # ========== 5. ACTIVITY TRENDS ==========
    eda_report["activity_trends"] = {
        "description": "Activity trends - Numbers/sales/cost",
        "metrics": {}
    }
    
    # Sales trend
    if target_col in df.columns:
        sales_trend = df_copy.groupby("month_str")[target_col].sum().reset_index()
        sales_trend.columns = ["month", "sales"]
        eda_report["activity_trends"]["sales_trend"] = sales_trend.to_dict(orient="list")
    
    # Cost trend (sum of all promotional channels with cost assumptions)
    cost_trend_data = {}
    for promo_col in promo_cols:
        if promo_col in df.columns:
            cost_multiplier = promo_cost_assumptions.get(promo_col, 1.0)
            monthly_volume = df_copy.groupby("month_str")[promo_col].sum()
            cost_trend_data[promo_col] = {
                month: volume * cost_multiplier 
                for month, volume in monthly_volume.to_dict().items()
            }
    
    if cost_trend_data:
        eda_report["activity_trends"]["cost_trends"] = cost_trend_data
    
    # Combined activity metrics
    combined_dict = {target_col: "sum" if target_col in df.columns else "count"}
    combined_dict.update({col: "sum" for col in promo_cols if col in df.columns})
    
    combined_activity = df_copy.groupby("month_str").agg(combined_dict).reset_index()
    combined_activity.columns = ["month"] + [col for col in combined_activity.columns[1:]]
    eda_report["activity_trends"]["combined_metrics"] = combined_activity.to_dict(orient="list")
    
    # ========== SUMMARY STATISTICS ==========
    eda_report["summary_statistics"] = {
        "total_rows": int(len(df)),
        "total_unique_territories": int(df[id_col].nunique()) if id_col in df.columns else 0,
        "months_covered": sorted(df_copy["month_str"].dropna().unique().tolist()),
        "total_sales": float(df[target_col].sum()) if target_col in df.columns else 0,
        "channel_count": len(promo_cols)
    }
    
    # Save report if path provided
    # Compute output path based on Kedro's default data directory
    # BASE_DIR = Path(__file__).resolve().parent
    PROJECT_ROOT = Path.cwd()
    FILE_PATH = PROJECT_ROOT.parent
    output_path = FILE_PATH/"Data" / "08_reporting" / "eda_report.json"
    print("------------------------------------------------------")
    print(output_path)
    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save main JSON report
        with open(output_path, "w") as f:
            json.dump(eda_report, f, indent=2, default=str)
        
        # Create individual results directory
        results_dir = output_path.parent / "eda_results"
        results_dir.mkdir(parents=True, exist_ok=True)
        
        # ========== SAVE 1. SALES SUMMARY TABLES ==========
        sales_summary = eda_report.get("sales_summary", {})
        
        if "monthly_sales" in sales_summary:
            monthly_sales_df = pd.DataFrame(sales_summary["monthly_sales"])
            monthly_sales_df.to_csv(results_dir / "01_monthly_sales_summary.csv", index=False)
        
        if "territory_wise" in sales_summary:
            territory_df = pd.DataFrame(sales_summary["territory_wise"])
            territory_df.to_csv(results_dir / "02_territory_wise_sales.csv", index=False)
        
        # ========== SAVE 2. MARKETING CHANNELS TABLES ==========
        marketing_channels = eda_report.get("marketing_channels", {})
        for channel, data in marketing_channels.items():
            if channel not in ["description", "metrics"] and "monthly_summary" in data:
                channel_df = pd.DataFrame(data["monthly_summary"])
                channel_df.to_csv(results_dir / f"03_channel_{channel}_monthly_summary.csv", index=False)
        
        # ========== SAVE 3. MARKETING SUMMARIES TABLES ==========
        marketing_summaries = eda_report.get("marketing_summaries", {})
        for channel, data in marketing_summaries.items():
            if channel not in ["description", "metrics"]:
                contrib_df = pd.DataFrame(data)
                contrib_df.to_csv(results_dir / f"04_contribution_{channel}_monthly.csv", index=False)
        
        # ========== SAVE 4. COST BREAKDOWN PIE CHARTS ==========
        cost_breakdown = eda_report.get("cost_breakdown", {})
        year_keys = sorted([k for k in cost_breakdown.keys() if k.startswith("year_")])
        display_indices = [0, len(year_keys)//2, len(year_keys)-1] if len(year_keys) >= 3 else list(range(len(year_keys)))
        display_year_keys = [year_keys[i] for i in display_indices if i < len(year_keys)]
        
        if display_year_keys:
            fig, axes = plt.subplots(1, len(display_year_keys), figsize=(6*len(display_year_keys), 5))
            
            if len(display_year_keys) == 1:
                axes = [axes]
            
            for idx, year_key in enumerate(display_year_keys):
                breakdown = cost_breakdown[year_key]
                if breakdown:
                    labels = list(breakdown.keys())
                    sizes = list(breakdown.values())
                    filtered_labels = [l for l, s in zip(labels, sizes) if s > 0]
                    filtered_sizes = [s for s in sizes if s > 0]
                    
                    if filtered_sizes:
                        axes[idx].pie(filtered_sizes, labels=filtered_labels, autopct='%1.1f%%', startangle=90)
                        axes[idx].set_title(year_key.replace("year_", ""))
            
            plt.tight_layout()
            plt.savefig(results_dir / "05_cost_breakdown_pie_charts.png", dpi=300, bbox_inches='tight')
            plt.close()
        
        # ========== SAVE 5. ACTIVITY TRENDS ==========
        activity_trends = eda_report.get("activity_trends", {})
        
        # Save Sales Trend Chart
        if "sales_trend" in activity_trends:
            sales_trend_data = activity_trends["sales_trend"]
            sales_trend_df = pd.DataFrame(sales_trend_data)
            sales_trend_df.to_csv(results_dir / "06_sales_trend_monthly.csv", index=False)
            
            # Plot and save sales trend chart
            plt.figure(figsize=(14, 5))
            plt.plot(sales_trend_df['month'], sales_trend_df['sales'], marker='o', linewidth=2, markersize=6, color='green')
            plt.xlabel('Month')
            plt.ylabel('Sales')
            plt.title('Monthly Sales Trend Over Time')
            plt.xticks(rotation=45)
            plt.grid(True, alpha=0.3)
            plt.tight_layout()
            plt.savefig(results_dir / "06_sales_trend_chart.png", dpi=300, bbox_inches='tight')
            plt.close()
        
        # Save Cost Trends Chart
        if "cost_trends" in activity_trends:
            cost_trends = activity_trends["cost_trends"]
            
            # Create chart for cost trends
            plt.figure(figsize=(14, 6))
            for channel, trend_data in cost_trends.items():
                months = sorted(trend_data.keys())
                values = [trend_data[m] for m in months]
                plt.plot(months, values, marker='o', label=channel, linewidth=2)
            
            plt.xlabel('Month')
            plt.ylabel('Cost (adjusted by multiplier)')
            plt.title('Cost Trends by Channel Over Time')
            plt.legend()
            plt.xticks(rotation=45)
            plt.grid(True, alpha=0.3)
            plt.tight_layout()
            plt.savefig(results_dir / "07_cost_trends_by_channel.png", dpi=300, bbox_inches='tight')
            plt.close()
        
        # Save Combined Metrics Table
        if "combined_metrics" in activity_trends:
            combined_data = activity_trends["combined_metrics"]
            combined_df = pd.DataFrame(combined_data)
            combined_df.to_csv(results_dir / "08_combined_activity_metrics.csv", index=False)
    
    return eda_report


def generate_promotional_channel_analysis(
    df: pd.DataFrame,
    month_col: str,
    promo_cols: list,
) -> Dict:
    """
    Generate Promotional Channel Analysis - Cumulative Sum & Month-wise Differences
    Analyzes promotional channels with cumulative trends and month-on-month changes
    
    Args:
        df: Input dataframe with promotional data
        month_col: Month column name
        promo_cols: List of promotional channel columns
    
    Returns:
        Dictionary with channel analysis results and visualizations
    """
    
    # Prepare output directory
    PROJECT_ROOT = Path.cwd()
    FILE_PATH = PROJECT_ROOT.parent
    output_dir = FILE_PATH/"Data" / "08_reporting" / "promotional_channel_analysis"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Prepare data - ensure month column git is datetime
    df_channel = df.copy()
    df_channel["month"] = pd.to_datetime(df_channel[month_col], errors="coerce", dayfirst=True)
    df_channel["month_str"] = df_channel["month"].dt.strftime("%Y-%m")
    
    # Monthly aggregation for each channel
    monthly_channel_units = df_channel.groupby("month_str")[promo_cols].sum().reset_index()
    monthly_channel_units = monthly_channel_units.sort_values("month_str")
    
    print("\n" + "="*100)
    print("PROMOTIONAL CHANNEL ANALYSIS: CUMULATIVE SUM & MONTH-WISE DIFFERENCES")
    print("="*100)
    
    print("\n📊 1. MONTHLY UNITS BY CHANNEL")
    print("-" * 100)
    print(monthly_channel_units.to_string(index=False))
    
    # Calculate cumulative sum for each channel
    cumulative_units = monthly_channel_units.copy()
    for col in promo_cols:
        if col in cumulative_units.columns:
            cumulative_units[f"{col}_cumulative"] = cumulative_units[col].cumsum()
    
    print("\n📈 2. CUMULATIVE UNITS BY CHANNEL (MONTH-WISE)")
    print("-" * 100)
    cumulative_display = cumulative_units[["month_str"] + [f"{col}_cumulative" for col in promo_cols if f"{col}_cumulative" in cumulative_units.columns]]
    print(cumulative_display.to_string(index=False))
    
    # Calculate month-wise differences (MoM change)
    monthly_diff = monthly_channel_units.copy()
    for col in promo_cols:
        if col in monthly_diff.columns:
            monthly_diff[f"{col}_mom_diff"] = monthly_diff[col].diff()
    
    print("\n📉 3. MONTH-WISE DIFFERENCES (MONTH-ON-MONTH CHANGE)")
    print("-" * 100)
    diff_display = monthly_diff[["month_str"] + [f"{col}_mom_diff" for col in promo_cols if f"{col}_mom_diff" in monthly_diff.columns]]
    print(diff_display.to_string(index=False))
    
    # Create visualization with primary (cumulative) and secondary (differences) axes
    fig, ax1 = plt.subplots(figsize=(16, 8))
    
    # Define colors for channels
    colors = plt.cm.tab10(np.linspace(0, 1, len(promo_cols)))
    
    # Plot cumulative sum on primary Y-axis
    for idx, col in enumerate(promo_cols):
        if col in cumulative_units.columns:
            cum_col = f"{col}_cumulative"
            ax1.plot(cumulative_units["month_str"], cumulative_units[cum_col], 
                    marker='o', linewidth=2.5, label=f"{col} (Cumulative)", color=colors[idx])
    
    ax1.set_xlabel("Month", fontsize=12, fontweight='bold')
    ax1.set_ylabel("Cumulative Units", fontsize=12, fontweight='bold', color='blue')
    ax1.tick_params(axis='y', labelcolor='blue')
    ax1.grid(True, alpha=0.3)
    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45, ha='right')
    
    # Create secondary Y-axis for month-wise differences
    ax2 = ax1.twinx()
    for idx, col in enumerate(promo_cols):
        if col in monthly_diff.columns:
            diff_col = f"{col}_mom_diff"
            ax2.plot(monthly_diff["month_str"], monthly_diff[diff_col], 
                    marker='s', linewidth=2, linestyle='--', label=f"{col} (MoM Diff)", 
                    color=colors[idx], alpha=0.6)
    
    ax2.set_ylabel("Month-on-Month Change", fontsize=12, fontweight='bold', color='green')
    ax2.tick_params(axis='y', labelcolor='green')
    
    # Combine legends
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc='upper left', fontsize=9)
    
    plt.title("Channel Units: Cumulative Sum (Primary) & Month-on-Month Change (Secondary)", 
             fontsize=14, fontweight='bold', pad=20)
    plt.tight_layout()
    
    # Save visualization
    chart_file = output_dir / "promotional_channel_analysis.png"
    plt.savefig(chart_file, dpi=300, bbox_inches='tight')
    plt.close()
    
    # ========== INDIVIDUAL CHANNEL ANALYSIS - SEPARATE GRAPHS ==========
    print("\n" + "="*100)
    print("INDIVIDUAL CHANNEL ANALYSIS - CUMULATIVE & MONTH-WISE DIFFERENCES")
    print("="*100)
    
    # Get all available metric columns (sales, units, etc.)
    available_metrics = []
    for possible_col in ['sales', 'Sales', 'SALES', 'units', 'Units', 'UNITS']:
        if possible_col in df_channel.columns:
            available_metrics.append(possible_col)
    
    # Create individual graphs for each channel
    num_channels = len(promo_cols)
    colors_individual = plt.cm.Set3(np.linspace(0, 1, num_channels))
    
    for channel_idx, col in enumerate(promo_cols):
        if col in monthly_channel_units.columns:
            print(f"\n📊 {col.upper()}")
            print("-" * 100)
            
            # If we have multiple metrics, create side-by-side comparison
            if len(available_metrics) > 1:
                # Create side-by-side figures for each metric pair
                fig = plt.figure(figsize=(28, 12))
                
                cum_col = f"{col}_cumulative"
                months = cumulative_units["month_str"]
                cumulative_values = cumulative_units[cum_col]
                monthly_units = monthly_channel_units[col].values
                diff_col = f"{col}_mom_diff"
                mom_values = monthly_diff[diff_col]
                
                # Create subplots for each metric (2 columns: top and bottom rows)
                for metric_idx, metric_col in enumerate(available_metrics):
                    # Top subplot: Cumulative metrics (side by side)
                    ax1 = plt.subplot(2, len(available_metrics), metric_idx + 1)
                    
                    # Calculate conditional monthly metric (only when channel is non-zero)
                    df_for_metric = df_channel.copy()
                    df_for_metric["has_channel"] = (df_for_metric[col] >= 0).astype(int) #change this to 0 if you want only include channels which are non_zero
                    df_for_metric["conditional_metric"] = df_for_metric[metric_col] * df_for_metric["has_channel"]
                    
                    monthly_conditional_metric = df_for_metric.groupby("month_str")["conditional_metric"].sum().reset_index()
                    monthly_conditional_metric = monthly_conditional_metric.sort_values("month_str")
                    conditional_values = monthly_conditional_metric["conditional_metric"].values
                    
                    # Primary axis: Cumulative line
                    ax1.plot(months, cumulative_values, marker='o', linewidth=2.5, markersize=6, 
                            color=colors_individual[channel_idx], label=f"{col} (Cumulative)", zorder=2)
                    ax1.fill_between(range(len(months)), cumulative_values, alpha=0.2, 
                                     color=colors_individual[channel_idx])
                    
                    # Add conditional metric as bar chart (monthly values, not cumulative)
                    ax1_bar = ax1.twinx()
                    ax1_bar.bar(range(len(months)), conditional_values, alpha=0.6, 
                               color='#e8b4d4', edgecolor='#9467bd', linewidth=0.8,
                               label=f"Conditional {metric_col}")
                    ax1_bar.set_ylabel(f"Monthly {metric_col}", fontsize=9, fontweight='bold', color='#9467bd')
                    ax1_bar.tick_params(axis='y', labelcolor='#9467bd', labelsize=8)
                    
                    ax1.set_ylabel("Cumulative Units", fontsize=9, fontweight='bold')
                    ax1.set_title(f"{col.upper()} - {metric_col.upper()}\nCumulative & Conditional", fontsize=10, fontweight='bold')
                    ax1.grid(True, alpha=0.3, axis='y')
                    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45, ha='right', fontsize=8)
                    
                    # Tertiary axis for this subplot: Monthly units added
                    ax1_twin = ax1.twinx()
                    ax1_twin.spines['right'].set_position(('outward', 50))
                    # Use a lighter shade of the channel color for consistency
                    monthly_line_color = tuple(c * 0.6 + 0.4 for c in colors_individual[channel_idx][:3]) if len(colors_individual[channel_idx]) >= 3 else '#d4a574'
                    ax1_twin.plot(range(len(months)), monthly_units, marker='s', linewidth=2, markersize=4,
                                 color='#d4a574', label=f"{col} (Monthly)", alpha=0.8, zorder=1)
                    ax1_twin.set_ylabel("Monthly Units", fontsize=9, fontweight='bold', color='#d4a574')
                    ax1_twin.tick_params(axis='y', labelcolor='#d4a574', labelsize=8)
                    
                    # Combine legends from all axes
                    lines1, labels1 = ax1.get_legend_handles_labels()
                    lines2, labels2 = ax1_bar.get_legend_handles_labels()
                    lines3, labels3 = ax1_twin.get_legend_handles_labels()
                    ax1.legend(lines1 + lines2 + lines3, labels1 + labels2 + labels3, fontsize=7, loc='upper left')
                    
                    # Bottom subplot: Month-on-Month Difference (side by side)
                    ax2 = plt.subplot(2, len(available_metrics), len(available_metrics) + metric_idx + 1)
                    
                    colors_bars = ['green' if x >= 0 else 'red' for x in mom_values]
                    ax2.bar(months, mom_values, color=colors_bars, alpha=0.7, edgecolor='black', linewidth=0.8)
                    ax2.axhline(y=0, color='black', linestyle='--', linewidth=1)
                    ax2.set_ylabel("MoM Change", fontsize=9, fontweight='bold')
                    ax2.set_title(f"{col.upper()} - {metric_col.upper()}\nMonth-on-Month", fontsize=10, fontweight='bold')
                    ax2.grid(True, alpha=0.3, axis='y')
                    plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45, ha='right', fontsize=8)
                
                plt.suptitle(f"{col.upper()} - Sales & Units Comparison (Side by Side)", 
                            fontsize=14, fontweight='bold', y=0.995)
                plt.tight_layout()
                
                # Save side-by-side comparison chart
                channel_chart_file = output_dir / f"{col}_sidebyside_comparison.png"
                plt.savefig(channel_chart_file, dpi=300, bbox_inches='tight')
                plt.close()
                
                # Also save individual charts for each metric
                for metric_col in available_metrics:
                    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10))
                    
                    # Calculate conditional monthly metric (only when channel is non-zero)
                    df_for_metric = df_channel.copy()
                    df_for_metric["has_channel"] = (df_for_metric[col] >= 0).astype(int)
                    df_for_metric["conditional_metric"] = df_for_metric[metric_col] * df_for_metric["has_channel"]
                    
                    monthly_conditional_metric = df_for_metric.groupby("month_str")["conditional_metric"].sum().reset_index()
                    monthly_conditional_metric = monthly_conditional_metric.sort_values("month_str")
                    conditional_values = monthly_conditional_metric["conditional_metric"].values
                    
                    # Primary axis: Cumulative line for channel
                    ax1.plot(months, cumulative_values, marker='o', linewidth=3, markersize=8, 
                            color=colors_individual[channel_idx], label=f"{col} (Cumulative)", zorder=3)
                    ax1.fill_between(range(len(months)), cumulative_values, alpha=0.3, 
                                     color=colors_individual[channel_idx])
                    
                    ax1.set_ylabel("Cumulative Units", fontsize=11, fontweight='bold', color=colors_individual[channel_idx])
                    ax1.tick_params(axis='y', labelcolor=colors_individual[channel_idx])
                    
                    # Secondary axis: Bar chart for conditional metric (monthly values, not cumulative)
                    ax1_cond = ax1.twinx()
                    ax1_cond.bar(range(len(months)), conditional_values, alpha=0.6, 
                                color='#e8b4d4', edgecolor='#9467bd', linewidth=0.8,
                                label=f"Conditional {metric_col} when {col} Active")
                    ax1_cond.set_ylabel(f"Monthly {metric_col}", fontsize=11, fontweight='bold', color='#9467bd')
                    ax1_cond.tick_params(axis='y', labelcolor='#9467bd')
                    ax1.grid(True, alpha=0.3, axis='y')
                    
                    # Tertiary axis: Monthly units added (line)
                    ax1_monthly = ax1.twinx()
                    ax1_monthly.spines['right'].set_position(('outward', 60))
                    ax1_monthly.plot(range(len(months)), monthly_units, marker='s', linewidth=2.5, markersize=6,
                                    color='#d4a574', label=f"{col} (Monthly Added)", alpha=0.8, zorder=2)
                    ax1_monthly.set_ylabel("Monthly Units Added", fontsize=11, fontweight='bold', color='#d4a574')
                    ax1_monthly.tick_params(axis='y', labelcolor='#d4a574')
                    
                    # Combine legends from all axes
                    lines1, labels1 = ax1.get_legend_handles_labels()
                    lines2, labels2 = ax1_cond.get_legend_handles_labels()
                    lines3, labels3 = ax1_monthly.get_legend_handles_labels()
                    ax1.legend(lines1 + lines2 + lines3, labels1 + labels2 + labels3, loc='upper left', fontsize=9)
                    
                    # Add value labels on cumulative line points
                    for i, (month, value) in enumerate(zip(months, cumulative_values)):
                        ax1.text(i, value, f'{value:,.0f}', ha='center', va='bottom', fontsize=6)
                    
                    # Add value labels on monthly line
                    for i, value in enumerate(monthly_units):
                        if value > 0:
                            ax1_monthly.text(i, value, f'{value:,.0f}', ha='center', va='bottom', fontsize=6, color='#d4a574')
                            ax1_twin.text(i, value, f'{value:,.0f}', ha='center', va='bottom', fontsize=7, color='#d4a574')
                    
                    # Subplot 2: Month-on-Month Difference Bar Chart
                    colors_bars = ['green' if x >= 0 else 'red' for x in mom_values]
                    ax2.bar(months, mom_values, color=colors_bars, alpha=0.7, edgecolor='black', linewidth=1.2)
                    ax2.axhline(y=0, color='black', linestyle='--', linewidth=1)
                    ax2.set_xlabel("Month", fontsize=11, fontweight='bold')
                    ax2.set_ylabel("Month-on-Month Change", fontsize=11, fontweight='bold')
                    ax2.set_title(f"{col.upper()} - Month-on-Month Change (MoM)", fontsize=13, fontweight='bold')
                    ax2.grid(True, alpha=0.3, axis='y')
                    
                    # Add value labels on bars
                    for i, (month, value) in enumerate(zip(months, mom_values)):
                        if not pd.isna(value):
                            ax2.text(i, value, f'{value:,.0f}', ha='center', 
                                    va='bottom' if value >= 0 else 'top', fontsize=8)
                    
                    # Rotate x-axis labels
                    plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45, ha='right')
                    
                    plt.tight_layout()
                    
                    # Save individual channel chart with metric name
                    channel_chart_file = output_dir / f"{col}_{metric_col.lower()}_analysis.png"
                    plt.savefig(channel_chart_file, dpi=300, bbox_inches='tight')
                    plt.close()
                    
                    print(f"\n  📊 {metric_col.upper()} Analysis:")
                    print(f"     Conditional {metric_col} when {col} > 0:")
                    print(f"       Total: {monthly_conditional_metric['conditional_metric'].sum():,.2f}")
                    print(f"       Final Monthly Value: {conditional_values[-1]:,.2f}")
            else:
                # Single metric - create individual graph
                fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10))
                
                cum_col = f"{col}_cumulative"
                months = cumulative_units["month_str"]
                cumulative_values = cumulative_units[cum_col]
                monthly_units = monthly_channel_units[col].values
                diff_col = f"{col}_mom_diff"
                mom_values = monthly_diff[diff_col]
                metric_col = available_metrics[0] if available_metrics else 'sales'
                
                # Calculate conditional cumulative metric
                df_for_metric = df_channel.copy()
                df_for_metric["has_channel"] = (df_for_metric[col] > 0).astype(int)
                df_for_metric["conditional_metric"] = df_for_metric[metric_col] * df_for_metric["has_channel"]
                
                monthly_conditional_metric = df_for_metric.groupby("month_str")["conditional_metric"].sum().reset_index()
                monthly_conditional_metric = monthly_conditional_metric.sort_values("month_str")
                monthly_conditional_metric["conditional_cumulative"] = monthly_conditional_metric["conditional_metric"].cumsum()
                conditional_cumulative = monthly_conditional_metric["conditional_cumulative"].values
                
                # Primary axis: Cumulative line
                ax1.plot(months, cumulative_values, marker='o', linewidth=3, markersize=8, 
                        color=colors_individual[channel_idx], label=f"{col} (Cumulative)")
                ax1.fill_between(range(len(months)), cumulative_values, alpha=0.3, 
                                 color=colors_individual[channel_idx])
                
                ax1.plot(months, conditional_cumulative, marker='^', linewidth=2.5, markersize=7,
                        color=colors_individual[channel_idx], linestyle='--', alpha=0.6,
                        label=f"Conditional {metric_col} when {col} Active")
                
                ax1.set_ylabel("Cumulative Units", fontsize=11, fontweight='bold')
                ax1.set_title(f"{col.upper()} - Cumulative Units & Conditional {metric_col.upper()}", fontsize=13, fontweight='bold')
                ax1.grid(True, alpha=0.3)
                ax1.legend(fontsize=10)
                
                # Bottom: MoM chart
                colors_bars = ['green' if x >= 0 else 'red' for x in mom_values]
                ax2.bar(months, mom_values, color=colors_bars, alpha=0.7, edgecolor='black', linewidth=1.2)
                ax2.axhline(y=0, color='black', linestyle='--', linewidth=1)
                ax2.set_xlabel("Month", fontsize=11, fontweight='bold')
                ax2.set_ylabel("Month-on-Month Change", fontsize=11, fontweight='bold')
                ax2.set_title(f"{col.upper()} - Month-on-Month Change", fontsize=13, fontweight='bold')
                ax2.grid(True, alpha=0.3, axis='y')
                
                plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45, ha='right')
                plt.tight_layout()
                
                channel_chart_file = output_dir / f"{col}_single_analysis.png"
                plt.savefig(channel_chart_file, dpi=300, bbox_inches='tight')
                plt.close()
            
            # Print channel statistics (units only)
            total_units = monthly_channel_units[col].sum()
            avg_monthly = monthly_channel_units[col].mean()
            max_monthly = monthly_channel_units[col].max()
            min_monthly = monthly_channel_units[col].min()
            std_monthly = monthly_channel_units[col].std()
            final_cumulative = cumulative_units[cum_col].iloc[-1]
            
            print(f"\n  📈 Statistics:")
            print(f"     Total Units: {total_units:,.2f}")
            print(f"     Average Monthly: {avg_monthly:,.2f}")
            print(f"     Std Dev: {std_monthly:,.2f}")
            print(f"     Max Month: {max_monthly:,.2f}")
            print(f"     Min Month: {min_monthly:,.2f}")
            print(f"     Final Cumulative: {final_cumulative:,.2f}")
            
            # Calculate growth rate
            if min_monthly > 0:
                growth_rate = ((max_monthly - min_monthly) / min_monthly) * 100
                print(f"     Growth Rate (Max/Min): {growth_rate:,.1f}%")
            
            # Print month-wise data
            print(f"\n  📊 Monthly Data:")
            channel_data = pd.DataFrame({
                'Month': months,
                'Units': monthly_channel_units[col].values,
                'Cumulative': cumulative_values.values,
                'MoM Change': monthly_diff[diff_col].values
            })
            print(channel_data.to_string(index=False))
    
    # Summary statistics
    print("\n📊 4. SUMMARY STATISTICS")
    print("-" * 100)
    for col in promo_cols:
        if col in monthly_channel_units.columns:
            total_units = monthly_channel_units[col].sum()
            avg_monthly = monthly_channel_units[col].mean()
            max_monthly = monthly_channel_units[col].max()
            min_monthly = monthly_channel_units[col].min()
            final_cumulative = cumulative_units[f"{col}_cumulative"].iloc[-1]
            
            print(f"\n{col.upper()}:")
            print(f"  Total Units (Sum): {total_units:,.2f}")
            print(f"  Average Monthly Units: {avg_monthly:,.2f}")
            print(f"  Max Monthly Units: {max_monthly:,.2f}")
            print(f"  Min Monthly Units: {min_monthly:,.2f}")
            print(f"  Final Cumulative: {final_cumulative:,.2f}")
    
    print("\n" + "="*100)
    
    # Individual channel analysis
    print("\n" + "="*100)
    print("INDIVIDUAL CHANNEL ANALYSIS - CUMULATIVE & MONTH-WISE DIFFERENCES")
    print("="*100)
    
    channel_analysis_results = {
        "description": "Promotional Channel Analysis",
        "output_directory": str(output_dir),
        "monthly_units": monthly_channel_units.to_dict(orient="list"),
        "cumulative_units": cumulative_units.to_dict(orient="list"),
        "monthly_differences": monthly_diff.to_dict(orient="list"),
        "chart_file": str(chart_file),
    }
    
    # Save analysis results to JSON
    results_file = output_dir / "promotional_channel_analysis_results.json"
    with open(results_file, 'w') as f:
        json.dump(channel_analysis_results, f, indent=2, default=str)
    
    return channel_analysis_results
