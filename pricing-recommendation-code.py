import pandas as pd
import numpy as np
import warnings
warnings.filterwarnings('ignore')

def clean_numeric_value(value):
    """
    Clean and convert numeric values from messy CSV data
    """
    if pd.isna(value) or value is None:
        return 0

    value_str = str(value).strip()

    if value_str in ['', '-', ' -   ', 'N/A', 'NA', 'null']:
        return 0

    value_str = value_str.replace(',', '').replace(' ', '')

    try:
        return float(value_str)
    except ValueError:
        try:
            return int(value_str)
        except ValueError:
            return 0

def analyze_dual_pricing_recommendation(df):
    """
    Analyze pricing recommendations for BOTH NA and EME markets
    """
    results = []

    for index, row in df.iterrows():
        try:
            part = str(row['Part']).strip() if pd.notna(row['Part']) else f"Row_{index+1}"

            # Clean all numeric values
            us_net = clean_numeric_value(row['US Net'])
            eme_net = clean_numeric_value(row.get('eme net', row.get('EME Net', 0)))
            eme_qty = clean_numeric_value(row['EME R12M Qty'])
            na_qty = clean_numeric_value(row['NA R12M Qty'])
            na_machines = clean_numeric_value(row['NA Machine Qty'])
            eme_machines = clean_numeric_value(row['EME Machine Qty'])
            print('Cleaning done')


            # Skip if missing critical pricing data
            if us_net <= 0 or eme_net <= 0:
                results.append(create_error_result(part, "Missing or invalid price data"))
                continue

            # Calculate key metrics
            price_ratio_na_to_eme = us_net / eme_net  # NA price relative to EME
            price_ratio_eme_to_na = eme_net / us_net  # EME price relative to NA

            penetration_na = (na_qty / na_machines * 100) if na_machines > 0 else 0
            penetration_eme = (eme_qty / eme_machines * 100) if eme_machines > 0 else 0

            # Determine market context
            if na_machines == 0 and na_qty > 10:
                na_market_context = "LEGACY_MARKET"
            else:
                na_market_context = "MODERN_MARKET"

            if eme_machines == 0 and eme_qty > 10:
                eme_market_context = "LEGACY_MARKET"
            else:
                eme_market_context = "MODERN_MARKET"

            # Get recommendations for BOTH regions
            na_recommendation, na_confidence, na_justification = get_na_recommendation(
                part, us_net, eme_net, na_qty, eme_qty, na_machines, eme_machines,
                price_ratio_na_to_eme, penetration_na, penetration_eme, na_market_context
            )

            eme_recommendation, eme_confidence, eme_justification = get_eme_recommendation(
                part, us_net, eme_net, na_qty, eme_qty, na_machines, eme_machines,
                price_ratio_eme_to_na, penetration_na, penetration_eme, eme_market_context
            )

            # Determine overall priority
            overall_priority = get_overall_priority(na_recommendation, eme_recommendation, na_confidence, eme_confidence)

            results.append({
                'Part': part,
                'US_Net': us_net,
                'EME_Net': eme_net,
                'Price_Ratio_NA_to_EME': round(price_ratio_na_to_eme, 2),
                'NA_R12M_Qty': na_qty,
                'EME_R12M_Qty': eme_qty,
                'NA_Machine_Qty': na_machines,
                'EME_Machine_Qty': eme_machines,
                'NA_Penetration_Rate': round(penetration_na, 4),
                'EME_Penetration_Rate': round(penetration_eme, 4),
                'NA_Market_Context': na_market_context,
                'EME_Market_Context': eme_market_context,
                'NA_Recommendation': na_recommendation,
                'NA_Confidence': na_confidence,
                'NA_Justification': na_justification,
                'EME_Recommendation': eme_recommendation,
                'EME_Confidence': eme_confidence,
                'EME_Justification': eme_justification,
                'Overall_Priority': overall_priority
            })

        except Exception as e:
            results.append(create_error_result(part if 'part' in locals() else f"Row_{index+1}", f"Processing error: {str(e)}"))

    return pd.DataFrame(results)

def get_na_recommendation(part, us_net, eme_net, na_qty, eme_qty, na_machines, eme_machines,
                         price_ratio, penetration_na, penetration_eme, market_context):
    """
    Get NA-focused pricing recommendations
    """

    # RULE 1: Legacy market
    if market_context == "LEGACY_MARKET":
        if price_ratio > 2.0:
            return "DECREASE NA PRICE", "High", "Legacy market: High price risk for loyal customers"
        elif price_ratio < 0.7:
            return "INCREASE NA PRICE", "Medium", "Legacy market: Opportunity to capture more value"
        else:
            return "NO NA PRICE CHANGE", "High", "Legacy market: Current pricing appropriate"

    # RULE 2: Extreme price disparity with poor NA penetration
    if price_ratio > 2.5 and penetration_eme > max(penetration_na * 2, 1):
        return "DECREASE NA PRICE", "High", f"NA price {price_ratio:.1f}x EME, but EME penetration better ({penetration_eme:.1f}% vs {penetration_na:.1f}%)"

    # RULE 3: Significant discount with good NA performance
    if price_ratio < 0.5 and penetration_na > 2:
        return "INCREASE NA PRICE", "High", f"NA price {1/price_ratio:.1f}x lower than EME with strong penetration ({penetration_na:.1f}%)"

    # RULE 4: Premium pricing with strong NA performance
    if price_ratio > 1.5 and penetration_na > penetration_eme:
        return "NO NA PRICE CHANGE", "High", f"Premium pricing working: {price_ratio:.1f}x EME price with better NA penetration"

    # RULE 5: Minimal market activity
    if penetration_na < 0.1:
        return "NO NA PRICE CHANGE", "Low", "Minimal NA market activity"

    return "NO NA PRICE CHANGE", "Medium", "NA pricing appears balanced"

def get_eme_recommendation(part, us_net, eme_net, na_qty, eme_qty, na_machines, eme_machines,
                          price_ratio, penetration_na, penetration_eme, market_context):
    """
    Get EME-focused pricing recommendations - IMPROVED VERSION
    """

    # NEW RULE: EME has huge price but terrible penetration compared to NA
    if price_ratio > 1.8 and penetration_na > penetration_eme * 10 and penetration_na > 1:
        return "DECREASE EME PRICE", "High", (
            f"EME price {price_ratio:.1f}x NA price but penetration extremely low ({penetration_eme:.3f}% vs NA's {penetration_na:.3f}%). "
            f"Price reduction could unlock significant EME growth."
        )

    # RULE 1: EME has huge price but terrible penetration (existing)
    if price_ratio > 2.0 and penetration_na > 10 and penetration_eme < 3:
        return "DECREASE EME PRICE", "High", f"EME price {price_ratio:.1f}x NA price but penetration only {penetration_eme:.1f}% vs NA's {penetration_na:.1f}%"

    # RULE 2: EME legacy market
    if market_context == "LEGACY_MARKET":
        if price_ratio > 2.0:
            return "DECREASE EME PRICE", "High", "EME legacy market: High price risk"
        elif price_ratio < 0.7:
            return "INCREASE EME PRICE", "Medium", "EME legacy market: Value capture opportunity"
        else:
            return "NO EME PRICE CHANGE", "High", "EME legacy market: Pricing appropriate"

    # RULE 3: EME significantly cheaper but underperforming
    if price_ratio < 0.6 and penetration_eme < 1 and penetration_na > 2:
        return "INCREASE EME PRICE", "Medium", f"EME price {1/price_ratio:.1f}x lower than NA but poor penetration ({penetration_eme:.1f}%)"

    # RULE 4: EME premium pricing with strong performance
    if price_ratio > 1.5 and penetration_eme > penetration_na:
        return "NO EME PRICE CHANGE", "High", f"EME premium pricing working: {price_ratio:.1f}x NA price with better penetration"

    # RULE 5: EME minimal activity (conservative fallback)
    if penetration_eme < 0.1:
        return "NO EME PRICE CHANGE", "Low", "Minimal EME market activity"

    return "NO EME PRICE CHANGE", "Medium", "EME pricing appears balanced"

def get_overall_priority(na_rec, eme_rec, na_conf, eme_conf):
    """
    Determine overall priority based on both recommendations
    """
    high_priority_actions = ["DECREASE NA PRICE", "DECREASE EME PRICE", "INCREASE NA PRICE", "INCREASE EME PRICE"]

    # If either has a high-confidence change recommendation
    if (na_rec in high_priority_actions and na_conf == "High") or (eme_rec in high_priority_actions and eme_conf == "High"):
        return "HIGH PRIORITY"
    elif (na_rec in high_priority_actions) or (eme_rec in high_priority_actions):
        return "MEDIUM PRIORITY"
    else:
        return "LOW PRIORITY"

def create_error_result(part, error_msg):
    """Create error result for problematic rows"""
    error_template = {
        'Part': part, 'US_Net': None, 'EME_Net': None, 'Price_Ratio_NA_to_EME': None,
        'NA_R12M_Qty': None, 'EME_R12M_Qty': None, 'NA_Machine_Qty': None, 'EME_Machine_Qty': None,
        'NA_Penetration_Rate': None, 'EME_Penetration_Rate': None, 'NA_Market_Context': 'ERROR',
        'EME_Market_Context': 'ERROR', 'NA_Recommendation': 'DATA_ERROR', 'NA_Confidence': 'Low',
        'NA_Justification': error_msg, 'EME_Recommendation': 'DATA_ERROR', 'EME_Confidence': 'Low',
        'EME_Justification': error_msg, 'Overall_Priority': 'ERROR'
    }
    return error_template

# MAIN EXECUTION
def main():
    try:
        print("🔍 Loading CSV data...")

        try:
            df = pd.read_csv('/content/Quick win parts.csv', encoding='utf-8')
        except:
            try:
                df = pd.read_csv('/content/Quick win parts.csv', encoding='latin-1')
            except:
                df = pd.read_csv('/content/Quick win parts.csv', encoding='cp1252')

        print(f"📊 Loaded {len(df)} parts for DUAL analysis")

        # Run the dual analysis
        print("🔄 Analyzing BOTH NA and EME pricing...")
        results_df = analyze_dual_pricing_recommendation(df)

        # Save results
        output_filename = 'dual_pricing_recommendations.csv'
        results_df.to_csv(output_filename, index=False)

        # Generate summary
        total_parts = len(results_df)
        na_decrease = len(results_df[results_df['NA_Recommendation'] == 'DECREASE NA PRICE'])
        na_increase = len(results_df[results_df['NA_Recommendation'] == 'INCREASE NA PRICE'])
        eme_decrease = len(results_df[results_df['EME_Recommendation'] == 'DECREASE EME PRICE'])
        eme_increase = len(results_df[results_df['EME_Recommendation'] == 'INCREASE EME PRICE'])
        high_priority = len(results_df[results_df['Overall_Priority'] == 'HIGH PRIORITY'])

        print("\n📈 DUAL ANALYSIS SUMMARY:")
        print("=" * 60)
        print(f"Total Parts Analyzed: {total_parts}")
        print(f"High Priority Items: {high_priority}")
        print(f"\nNA Recommendations:")
        print(f"  - Decrease NA Price: {na_decrease} parts")
        print(f"  - Increase NA Price: {na_increase} parts")
        print(f"\nEME Recommendations:")
        print(f"  - Decrease EME Price: {eme_decrease} parts")
        print(f"  - Increase EME Price: {eme_increase} parts")
        print(f"\n💾 Results saved to: {output_filename}")

        # Show high priority examples
        high_priority_df = results_df[results_df['Overall_Priority'] == 'HIGH PRIORITY']
        if len(high_priority_df) > 0:
            print(f"\n🎯 HIGH PRIORITY RECOMMENDATIONS ({len(high_priority_df)} parts):")
            display_cols = ['Part', 'US_Net', 'EME_Net', 'NA_Recommendation', 'EME_Recommendation', 'Overall_Priority']
            print(high_priority_df[display_cols].head(10).to_string(index=False))

        # Show your specific example
        example_part = results_df[results_df['Part'] == 'ACW0479350']
        if len(example_part) > 0:
            print(f"\n🔍 YOUR EXAMPLE PART - ACW0479350:")
            print(f"NA Recommendation: {example_part['NA_Recommendation'].values[0]}")
            print(f"EME Recommendation: {example_part['EME_Recommendation'].values[0]}")
            print(f"NA Justification: {example_part['NA_Justification'].values[0]}")
            print(f"EME Justification: {example_part['EME_Justification'].values[0]}")

    except FileNotFoundError:
        print("❌ Error: CSV file not found")
    except Exception as e:
        print(f"❌ Error: {str(e)}")

if __name__ == "__main__":
    main()
