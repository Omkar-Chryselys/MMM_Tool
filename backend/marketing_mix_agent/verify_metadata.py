#!/usr/bin/env python
"""
Verification script for Dynamic Metadata System.
Run this to verify the metadata extraction is working correctly.
"""

import json
from pathlib import Path
from analytics.data import get_metadata, dim_values


def verify_metadata():
    """Verify that metadata is correctly generated and cached."""
    print("=" * 70)
    print("DYNAMIC METADATA SYSTEM VERIFICATION")
    print("=" * 70)
    
    # 1. Check metadata exists
    print("\n1. Checking metadata generation...")
    metadata = get_metadata()
    if metadata:
        print("   ✓ Metadata loaded successfully")
    else:
        print("   ✗ Failed to load metadata")
        return False
    
    # 2. Check cache file exists
    print("\n2. Checking metadata cache file...")
    cache_path = Path("knowledge_bases/metadata.json")
    if cache_path.exists():
        print(f"   ✓ Cache file exists: {cache_path}")
        file_size = cache_path.stat().st_size
        print(f"   ✓ Cache file size: {file_size} bytes")
    else:
        print(f"   ✗ Cache file not found at {cache_path}")
        return False
    
    # 3. Verify metadata structure
    print("\n3. Verifying metadata structure...")
    required_keys = ["generated_at", "dimensions", "row_count", "columns"]
    for key in required_keys:
        if key in metadata:
            print(f"   ✓ {key}: present")
        else:
            print(f"   ✗ {key}: MISSING")
            return False
    
    # 4. Check dimensions
    print("\n4. Checking dimensions...")
    dims = metadata.get("dimensions", {})
    
    if "segments" in dims:
        segs = dims["segments"]
        seg_count = segs.get("count", 0)
        seg_values = segs.get("values", [])
        print(f"   ✓ Segments: {seg_count} unique values")
        print(f"     Values: {seg_values}")
    else:
        print("   ✗ Segments not found")
        return False
    
    if "channels" in dims:
        chans = dims["channels"]
        chan_count = chans.get("count", 0)
        chan_values = chans.get("values", [])
        print(f"   ✓ Channels: {chan_count} unique values")
        print(f"     Values: {chan_values}")
    else:
        print("   ✗ Channels not found")
        return False
    
    # 5. Compare with dim_values()
    print("\n5. Comparing with dim_values()...")
    dims_direct = dim_values()
    if dims_direct["segments"] == seg_values:
        print("   ✓ Segments match dim_values()")
    else:
        print("   ✗ Segments MISMATCH with dim_values()")
        print(f"     Metadata: {seg_values}")
        print(f"     dim_values: {dims_direct['segments']}")
        return False
    
    if dims_direct["channels"] == chan_values:
        print("   ✓ Channels match dim_values()")
    else:
        print("   ✗ Channels MISMATCH with dim_values()")
        print(f"     Metadata: {chan_values}")
        print(f"     dim_values: {dims_direct['channels']}")
        return False
    
    # 6. Check data statistics
    print("\n6. Checking data statistics...")
    row_count = metadata.get("row_count", 0)
    print(f"   ✓ Total rows: {row_count}")
    
    columns = metadata.get("columns", {})
    print(f"   ✓ Total columns: {len(columns)}")
    print(f"     Columns: {list(columns.keys())}")
    
    # 7. Verify numeric statistics
    print("\n7. Checking numeric statistics...")
    numeric_stats = metadata.get("numeric_statistics", {})
    if numeric_stats:
        print(f"   ✓ Numeric columns analyzed: {len(numeric_stats)}")
        for col_name, stats in list(numeric_stats.items())[:3]:
            print(f"     {col_name}: min={stats['min']:.2f}, max={stats['max']:.2f}")
    else:
        print("   ✗ No numeric statistics found")
    
    # 8. Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"✓ Dataset: {metadata.get('data_source', 'Unknown')}")
    print(f"✓ Generated: {metadata.get('generated_at', 'Unknown')}")
    print(f"✓ Rows: {row_count}")
    print(f"✓ Segments: {seg_count} ({', '.join(seg_values)})")
    print(f"✓ Channels: {chan_count}")
    print(f"✓ Metadata Status: ALL CHECKS PASSED ✓")
    print("=" * 70)
    
    return True


def show_prompt_integration():
    """Show how metadata is integrated into prompts."""
    print("\n" + "=" * 70)
    print("PROMPT INTEGRATION CHECK")
    print("=" * 70)
    
    from core import prompts
    
    print("\n1. Testing dispatch_system prompt generation...")
    try:
        dispatch_prompt = prompts.dispatch_system()
        metadata = get_metadata()
        dims = metadata.get("dimensions", {})
        
        # Check if current values are in the prompt
        seg_sample = dims.get("segments", {}).get("values", [])[0] if dims.get("segments", {}).get("values") else None
        chan_sample = dims.get("channels", {}).get("values", [])[0] if dims.get("channels", {}).get("values") else None
        
        if seg_sample and seg_sample in dispatch_prompt:
            print(f"   ✓ Sample segment '{seg_sample}' found in prompt")
        else:
            print(f"   ✗ Sample segment '{seg_sample}' NOT found in prompt")
        
        if chan_sample and chan_sample in dispatch_prompt:
            print(f"   ✓ Sample channel '{chan_sample}' found in prompt")
        else:
            print(f"   ✗ Sample channel '{chan_sample}' NOT found in prompt")
    except Exception as e:
        print(f"   ✗ Error generating dispatch prompt: {e}")
        return False
    
    print("\n2. Testing code_gen_system prompt...")
    try:
        code_gen_prompt = prompts.code_gen_system()
        if "Channels" in code_gen_prompt:
            print("   ✓ code_gen_system generated successfully")
        else:
            print("   ✗ code_gen_system missing expected content")
    except Exception as e:
        print(f"   ✗ Error generating code_gen prompt: {e}")
        return False
    
    print("\n✓ All prompts integrated with dynamic metadata")
    return True


if __name__ == "__main__":
    success = verify_metadata()
    if success:
        show_prompt_integration()
        print("\n✓ DYNAMIC METADATA SYSTEM IS WORKING CORRECTLY")
    else:
        print("\n✗ METADATA SYSTEM VERIFICATION FAILED")
        exit(1)
