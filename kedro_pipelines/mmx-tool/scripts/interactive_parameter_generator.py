#!/usr/bin/env python
"""
Interactive Parameter Generator for MMX Tool
============================================
This script provides an interactive CLI to configure parameters for the Marketing Mix Model.
Users can dynamically select columns, set parameters, and generate a YAML configuration file.
"""

import pandas as pd
import yaml
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional


class InteractiveParameterGenerator:
    """Interactive parameter configuration tool for MMX."""
    
    def __init__(self):
        self.df = None
        self.file_path = None
        self.columns = []
        self.parameters = {}
        self.numeric_cols = []
        
    def clear_screen(self):
        """Clear terminal screen."""
        import os
        os.system('cls' if os.name == 'nt' else 'clear')
    
    def print_header(self, title: str):
        """Print formatted header."""
        print("\n" + "="*70)
        print(f" {title}".center(70))
        print("="*70 + "\n")
    
    def print_menu(self, options: List[str], title: str = "SELECT AN OPTION"):
        """Print formatted menu."""
        print(f"\n{title}:")
        print("-" * 70)
        for i, option in enumerate(options, 1):
            print(f"  [{i}] {option}")
        print()
    
    def get_choice(self, max_option: int, allow_multiple: bool = False) -> Any:
        """Get user choice from menu."""
        if allow_multiple:
            user_input = input("Enter choice(s) (comma-separated, e.g., 1,3,5): ").strip()
            try:
                choices = [int(x.strip()) - 1 for x in user_input.split(',')]
                if all(0 <= c < max_option for c in choices):
                    return choices
                print("❌ Invalid choice(s). Please try again.")
                return None
            except ValueError:
                print("❌ Invalid input. Please enter numbers separated by commas.")
                return None
        else:
            try:
                choice = int(input("Enter your choice: ").strip())
                if 0 < choice <= max_option:
                    return choice - 1
                print("❌ Invalid choice. Please try again.")
                return None
            except ValueError:
                print("❌ Invalid input. Please enter a number.")
                return None
    
    def load_data(self):
        """Load data from Excel or CSV file."""
        self.print_header("STEP 1: LOAD DATA FILE")
        
        while True:
            file_input = input("Enter file path (Excel .xlsx or CSV .csv): ").strip().strip('"')
            
            if not file_input:
                print("❌ File path cannot be empty.")
                continue
            
            file_path = Path(file_input)
            
            if not file_path.exists():
                print(f"❌ File not found: {file_path}")
                continue
            
            try:
                if file_path.suffix.lower() == '.xlsx':
                    self.df = pd.read_excel(file_path)
                elif file_path.suffix.lower() == '.csv':
                    self.df = pd.read_csv(file_path)
                else:
                    print("❌ Unsupported file format. Please use .xlsx or .csv")
                    continue
                
                self.file_path = file_path
                self.columns = self.df.columns.tolist()
                self.numeric_cols = self.df.select_dtypes(include=['number']).columns.tolist()
                
                print(f"\n✅ File loaded successfully!")
                print(f"   Shape: {self.df.shape[0]} rows × {self.df.shape[1]} columns")
                print(f"   File: {file_path.name}")
                
                # Show columns
                print(f"\n📋 Available Columns ({len(self.columns)}):")
                print("-" * 70)
                for i, col in enumerate(self.columns, 1):
                    dtype = str(self.df[col].dtype)
                    print(f"   [{i:2d}] {col:30s} ({dtype})")
                
                return True
                
            except Exception as e:
                print(f"❌ Error loading file: {str(e)}")
    
    def select_column(self, purpose: str, column_type: str = "any") -> Optional[str]:
        """Select a single column for a specific purpose."""
        self.print_header(f"SELECT: {purpose}")
        
        if column_type == "numeric":
            available_cols = self.numeric_cols
            type_desc = "numeric"
        else:
            available_cols = self.columns
            type_desc = "any"
        
        print(f"📋 Available {type_desc.upper()} Columns:")
        print("-" * 70)
        for i, col in enumerate(available_cols, 1):
            dtype = str(self.df[col].dtype)
            print(f"   [{i:2d}] {col:30s} ({dtype})")
        
        print(f"\nℹ️  Select column for: {purpose}")
        while True:
            choice = self.get_choice(len(available_cols))
            if choice is not None:
                selected = available_cols[choice]
                print(f"\n✅ Selected: {selected}")
                return selected
    
    def select_multiple_columns(self, purpose: str, column_type: str = "any", 
                               min_count: int = 1, max_count: Optional[int] = None) -> Optional[List[str]]:
        """Select multiple columns."""
        self.print_header(f"SELECT: {purpose} (Multiple)")
        
        if column_type == "numeric":
            available_cols = self.numeric_cols
            type_desc = "numeric"
        else:
            available_cols = self.columns
            type_desc = "any"
        
        print(f"📋 Available {type_desc.upper()} Columns:")
        print("-" * 70)
        for i, col in enumerate(available_cols, 1):
            dtype = str(self.df[col].dtype)
            print(f"   [{i:2d}] {col:30s} ({dtype})")
        
        if max_count:
            print(f"\nℹ️  Select {min_count}-{max_count} columns for: {purpose}")
        else:
            print(f"\nℹ️  Select {min_count}+ columns for: {purpose}")
        
        while True:
            choices = self.get_choice(len(available_cols), allow_multiple=True)
            if choices is not None:
                if len(choices) < min_count:
                    print(f"❌ Please select at least {min_count} column(s).")
                    continue
                if max_count and len(choices) > max_count:
                    print(f"❌ Please select at most {max_count} column(s).")
                    continue
                
                selected = [available_cols[i] for i in choices]
                print(f"\n✅ Selected {len(selected)} column(s):")
                for col in selected:
                    print(f"   • {col}")
                return selected
    
    def configure_core_columns(self):
        """Configure core column mappings."""
        self.print_header("STEP 2: CONFIGURE CORE COLUMNS")
        
        # ID Column
        id_col = self.select_column("ID Column (unique identifier for records)")
        if id_col:
            self.parameters['ID_column'] = id_col
        
        # Month Column
        month_col = self.select_column("Month/Date Column (time period identifier)")
        if month_col:
            self.parameters['month_column'] = month_col
        
        # Territory/Region Column (optional)
        self.print_header("OPTIONAL: Territory/Region Column")
        territory_options = ["Skip - No territory column", "Select a column"]
        self.print_menu(territory_options)
        choice = self.get_choice(len(territory_options))
        
        if choice == 1:
            territory_col = self.select_column("Territory/Region Column")
            if territory_col:
                self.parameters['territory_column'] = territory_col
        
        # Target Column (KPI)
        target_col = self.select_column("Target Column (Primary KPI/Sales/Revenue)", column_type="numeric")
        if target_col:
            self.parameters['target_col'] = target_col
        
        print("✅ Core columns configured!\n")
    
    def configure_channels(self):
        """Configure promotional channels."""
        self.print_header("STEP 3: CONFIGURE PROMOTIONAL CHANNELS")
        
        print("Select columns that represent promotional/marketing channels.")
        print("These are typically: spend, impressions, calls, emails, etc.\n")
        
        channels = self.select_multiple_columns(
            "Promotional Channels",
            column_type="numeric",
            min_count=1
        )
        
        if channels:
            self.parameters['channel_cols'] = channels
            print("✅ Promotional channels configured!\n")
    
    def configure_additional_metrics(self):
        """Configure additional metrics (optional)."""
        self.print_header("STEP 4: CONFIGURE ADDITIONAL METRICS (Optional)")
        
        # Get all non-target, non-channel numeric columns
        used_cols = set(self.parameters.get('channel_cols', []))
        used_cols.add(self.parameters.get('target_col', ''))
        
        available_metrics = [col for col in self.numeric_cols if col not in used_cols]
        
        if not available_metrics:
            print("ℹ️  No additional metrics available.\n")
            return
        
        print("Select additional metrics (e.g., Units, Volume, Transactions):")
        print("-" * 70)
        for i, col in enumerate(available_metrics, 1):
            dtype = str(self.df[col].dtype)
            print(f"   [{i:2d}] {col:30s} ({dtype})")
        
        print("\n   [0] Skip - No additional metrics")
        
        choice = input("Enter choice(s) (comma-separated) or 0 to skip: ").strip()
        
        if choice.strip() == '0' or choice.strip() == '':
            print("ℹ️  No additional metrics selected.\n")
        else:
            try:
                choices = [int(x.strip()) - 1 for x in choice.split(',')]
                if all(0 <= c < len(available_metrics) for c in choices):
                    metrics = [available_metrics[i] for i in choices]
                    self.parameters['additional_metrics'] = metrics
                    print(f"\n✅ Selected {len(metrics)} additional metric(s):")
                    for m in metrics:
                        print(f"   • {m}")
                else:
                    print("❌ Invalid choice(s).")
            except ValueError:
                print("❌ Invalid input.")
            print()
    
    def configure_model_features(self):
        """Configure model features."""
        self.print_header("STEP 5: CONFIGURE MODEL FEATURES")
        
        channels = self.parameters.get('channel_cols', [])
        
        print("Model features are typically transformations of channels.")
        print("Choose which transformations to apply:\n")
        
        transformations = [
            "adstock (decay effect)",
            "saturation (diminishing returns)",
            "saturation with workload correction",
            "log transformation",
            "interaction terms"
        ]
        
        self.print_menu(transformations, "AVAILABLE TRANSFORMATIONS")
        
        print("Select transformations (comma-separated, e.g., 1,3):")
        choice_input = input("Enter your choice(s): ").strip()
        
        try:
            choices = [int(x.strip()) - 1 for x in choice_input.split(',')]
            choices = [c for c in choices if 0 <= c < len(transformations)]
            
            if not choices:
                choices = [0]  # Default to adstock
            
            selected_transforms = [transformations[i] for i in choices]
            
            features = []
            for channel in channels:
                for transform in selected_transforms:
                    if transform == "adstock (decay effect)":
                        features.append(f"{channel}_adstock")
                    elif transform == "saturation (diminishing returns)":
                        features.append(f"{channel}_sat")
                    elif transform == "saturation with workload correction":
                        features.append(f"{channel}_sat_wc")
                    elif transform == "log transformation":
                        features.append(f"{channel}_log")
                    elif transform == "interaction terms":
                        features.append(f"{channel}_interaction")
            
            self.parameters['model_features'] = features
            
            print(f"\n✅ Generated {len(features)} model features:")
            for f in features:
                print(f"   • {f}")
            print()
            
        except ValueError:
            print("❌ Invalid input. Using default adstock features.")
            self.parameters['model_features'] = [f"{ch}_adstock" for ch in channels]
    
    def configure_parameters(self):
        """Configure parameter values for each channel."""
        self.print_header("STEP 6: CONFIGURE PARAMETER VALUES")
        
        channels = self.parameters.get('channel_cols', [])
        
        if not channels:
            print("❌ No channels configured yet.\n")
            return
        
        # Adstock Lambda
        print("\n📊 ADSTOCK LAMBDA (decay rate, 0-1, higher = longer effect)")
        print("-" * 70)
        adstock_lambda = {}
        
        for channel in channels:
            while True:
                try:
                    value = float(input(f"   {channel} (default 0.5): ").strip() or "0.5")
                    if 0 <= value <= 1:
                        adstock_lambda[channel] = value
                        break
                    print("   ❌ Please enter a value between 0 and 1.")
                except ValueError:
                    print("   ❌ Please enter a valid number.")
        
        self.parameters['adstock_lambda'] = adstock_lambda
        
        # Saturation Alpha
        print("\n📊 SATURATION ALPHA (diminishing returns, 0-1, higher = more saturation)")
        print("-" * 70)
        saturation_alpha = {}
        
        for channel in channels:
            while True:
                try:
                    value = float(input(f"   {channel} (default 0.7): ").strip() or "0.7")
                    if 0 <= value <= 1:
                        saturation_alpha[channel] = value
                        break
                    print("   ❌ Please enter a value between 0 and 1.")
                except ValueError:
                    print("   ❌ Please enter a valid number.")
        
        self.parameters['saturation_alpha'] = saturation_alpha
        
        # Cost Assumptions
        print("\n💰 COST ASSUMPTIONS (cost per unit for each channel)")
        print("-" * 70)
        cost_assumptions = {}
        
        for channel in channels:
            while True:
                try:
                    value = float(input(f"   {channel} (default 1.0): ").strip() or "1.0")
                    cost_assumptions[channel] = value
                    break
                except ValueError:
                    print("   ❌ Please enter a valid number.")
        
        self.parameters['promo_cost_assumptions'] = cost_assumptions
        
        print("\n✅ Parameters configured!\n")
    
    def configure_train_test_split(self):
        """Configure train/test split date."""
        self.print_header("STEP 7: CONFIGURE TRAIN/TEST SPLIT")
        
        print("Enter the date to split train and test data (YYYY-MM-DD format):")
        print("   Example: 2024-02-01")
        
        while True:
            split_date = input("   Train/Test Split Date (or press Enter for default 2024-02-01): ").strip() or "2024-02-01"
            
            # Basic validation
            try:
                pd.to_datetime(split_date)
                self.parameters['time_split'] = split_date
                print(f"✅ Split date set to: {split_date}\n")
                break
            except:
                print("❌ Invalid date format. Please use YYYY-MM-DD.")
    
    def preview_parameters(self):
        """Preview the configured parameters."""
        self.print_header("PARAMETER PREVIEW")
        
        print("Current Configuration:\n")
        for key, value in self.parameters.items():
            if isinstance(value, dict):
                print(f"{key}:")
                for k, v in value.items():
                    print(f"  {k}: {v}")
            elif isinstance(value, list):
                print(f"{key}:")
                for item in value:
                    print(f"  - {item}")
            else:
                print(f"{key}: {value}")
        
        print()
    
    def save_parameters(self, output_file: Optional[str] = None):
        """Save parameters to YAML file."""
        if output_file is None:
            output_file = input("\nEnter output file name (default: parameters_custom.yml): ").strip()
            if not output_file:
                output_file = "parameters_custom.yml"
        
        # Ensure .yml extension
        if not output_file.endswith('.yml') and not output_file.endswith('.yaml'):
            output_file += '.yml'
        
        # Use conf/base directory by default
        output_path = Path("conf/base") / output_file
        
        # If the path doesn't exist, ask for full path
        if not output_path.parent.exists():
            output_path = Path(output_file)
        
        try:
            # Add metadata
            config = {
                'description': f'Parameters generated for {self.file_path.name}',
                **self.parameters
            }
            
            with open(output_path, 'w') as f:
                yaml.dump(config, f, default_flow_style=False, sort_keys=False, allow_unicode=True)
            
            print(f"\n✅ Parameters saved successfully!")
            print(f"   File: {output_path.resolve()}")
            return True
            
        except Exception as e:
            print(f"\n❌ Error saving file: {str(e)}")
            return False
    
    def run_interactive(self):
        """Run the interactive configuration workflow."""
        self.clear_screen()
        self.print_header("WELCOME TO INTERACTIVE PARAMETER GENERATOR")
        
        print("""
This tool will guide you through configuring parameters for your
Marketing Mix Model using an interactive step-by-step process.

You'll be able to:
  ✓ Load your data file
  ✓ Select core columns (ID, Month, Target)
  ✓ Choose promotional channels
  ✓ Configure model features
  ✓ Set parameter values
  ✓ Generate a YAML configuration file

Let's get started!
        """)
        
        input("Press Enter to continue...")
        
        # Step 1: Load Data
        while not self.load_data():
            retry = input("\nTry again? (yes/no): ").strip().lower()
            if retry != 'yes' and retry != 'y':
                print("❌ Exiting...")
                return
        
        input("\nPress Enter to continue to next step...")
        
        # Step 2: Configure Core Columns
        self.configure_core_columns()
        input("Press Enter to continue...")
        
        # Step 3: Configure Channels
        self.configure_channels()
        input("Press Enter to continue...")
        
        # Step 4: Additional Metrics
        self.configure_additional_metrics()
        input("Press Enter to continue...")
        
        # Step 5: Model Features
        self.configure_model_features()
        input("Press Enter to continue...")
        
        # Step 6: Parameters
        self.configure_parameters()
        input("Press Enter to continue...")
        
        # Step 7: Train/Test Split
        self.configure_train_test_split()
        input("Press Enter to continue...")
        
        # Preview
        self.preview_parameters()
        input("Press Enter to continue...")
        
        # Confirmation
        self.print_header("CONFIRMATION")
        confirm = input("Save these parameters? (yes/no): ").strip().lower()
        
        if confirm in ['yes', 'y']:
            self.save_parameters()
            print("\n✅ Configuration complete! You can now use this file with your Kedro pipeline.")
        else:
            print("\n⚠️  Parameters not saved.")
        
        print("\nThank you for using Interactive Parameter Generator!")


def main():
    """Main entry point."""
    try:
        generator = InteractiveParameterGenerator()
        generator.run_interactive()
    except KeyboardInterrupt:
        print("\n\n❌ Interrupted by user. Exiting...")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ An error occurred: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
