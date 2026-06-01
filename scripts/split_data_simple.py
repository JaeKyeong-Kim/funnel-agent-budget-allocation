#!/usr/bin/env python3
"""
Split a flat campaign CSV into weekly files using only the Python standard library.

Usage:
    python3 scripts/split_data_simple.py
"""

import csv
from datetime import datetime
from pathlib import Path
from collections import defaultdict
import sys

def get_iso_week(date_str):
    """Convert a date string to a year-week label."""
    try:
        # 다양한 날짜 형식 시도
        for fmt in ['%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d']:
            try:
                date_obj = datetime.strptime(date_str.split('.')[0][:19], fmt[:len(date_str)])
                return date_obj.strftime('%Y-W%W')
            except:
                continue
        return None
    except:
        return None

def split_dataset():
    """Split the dataset into weekly CSV files."""
    input_file = Path("Dataset/campaign_data.csv")
    output_dir = Path("Dataset/weekly")
    
    if not input_file.exists():
        print(f"ERROR: could not find {input_file}.")
        return
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("=" * 60)
    print("Weekly Dataset Split Utility")
    print("=" * 60)
    print()
    print(f"Input file: {input_file}")
    print(f"Output directory: {output_dir}/")
    print()
    print("Processing rows...")
    
    # 주차별 데이터 수집
    weekly_data = defaultdict(list)
    header = None
    total_rows = 0
    invalid_rows = 0
    
    with open(input_file, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader)
        
        for i, row in enumerate(reader, 1):
            if i % 100000 == 0:
                print(f"  processed: {i:,} rows...", end='\r')
            
            total_rows += 1
            
            if len(row) == 0:
                continue
            
            # order_date는 첫 번째 컬럼
            order_date = row[0]
            iso_week = get_iso_week(order_date)
            
            if iso_week:
                weekly_data[iso_week].append(row)
            else:
                invalid_rows += 1
    
    print(f"  finished: {total_rows:,} rows")
    print()
    
    if invalid_rows > 0:
        print(f"WARNING: invalid dates in {invalid_rows:,} rows")
        print()
    
    # 주차별 파일 생성
    weeks = sorted(weekly_data.keys())
    print(f"Writing {len(weeks)} weekly files...")
    print()
    
    stats = []
    for week in weeks:
        output_file = output_dir / f"{week}.csv"
        rows = weekly_data[week]
        
        with open(output_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(header)
            writer.writerows(rows)
        
        file_size = output_file.stat().st_size / (1024 * 1024)
        print(f"OK {week}.csv ({len(rows):,} rows, {file_size:.2f} MB)")
        
        stats.append({
            'week': week,
            'rows': len(rows),
            'size_mb': file_size
        })
    
    # 통계 저장
    summary_file = output_dir / "_weekly_summary.txt"
    with open(summary_file, 'w') as f:
        f.write("Weekly dataset summary\n")
        f.write("=" * 60 + "\n\n")
        for stat in stats:
            f.write(f"{stat['week']}: {stat['rows']:,} rows ({stat['size_mb']:.2f} MB)\n")
        f.write(f"\nTotal weeks: {len(stats)}\n")
        f.write(f"Total rows: {sum(s['rows'] for s in stats):,}\n")
    
    print()
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 18 + "weekly split complete" + " " * 19 + "║")
    print("╠" + "=" * 58 + "╣")
    print(f"║ Input file:     {str(input_file):<40} ║")
    print(f"║ Total rows:     {total_rows:,} rows{' ' * (35 - len(f'{total_rows:,}'))}║")
    print(f"║ Weeks written:  {len(weeks)}{' ' * (45 - len(str(len(weeks))))}║")
    print(f"║ Output dir:     {str(output_dir)}/{' ' * (39 - len(str(output_dir)))}║")
    print(f"║ Week range:     {weeks[0]} ~ {weeks[-1]}{' ' * (23 - len(weeks[0]) - len(weeks[-1]))}║")
    print("╚" + "=" * 58 + "╝")
    print()
    print("Done.")

if __name__ == "__main__":
    try:
        split_dataset()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
