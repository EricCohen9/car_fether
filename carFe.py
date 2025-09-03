import requests
import json
from collections import defaultdict
import time
import sys
import re
import os

def clean_manufacturer_name(manufacturer):
    """
    Generic cleaning function to remove location/country suffixes from manufacturer names.
    Uses pattern recognition instead of hardcoded lists to be totally generic.
    """
    
    if not manufacturer:
        return manufacturer
        
    cleaned_name = manufacturer.strip()
    original_name = cleaned_name
    
    # Pattern 1: Remove common separators followed by location words
    # This catches patterns like "BMW-GERMANY", "BMW SPAIN", "BMW_FRANCE", etc.
    patterns_to_remove = [
        # Pattern for separated words (dash, space, underscore)
        r'[\s\-_]+[א-ת\w]+$',  # Any word after separator at the end
        
        # Pattern for Hebrew location suffixes (common endings that indicate places)
        r'\s+[א-ת]{3,}$',      # Hebrew words of 3+ characters at the end
        
        # Pattern for English location suffixes 
        r'[\s\-_]+[A-Z]{2,}$', # Uppercase words of 2+ characters after separator
        r'[\s\-_]+[A-Za-z]{4,}$', # Mixed case words of 4+ characters after separator
    ]
    
    for pattern in patterns_to_remove:
        # Try removing the pattern
        test_cleaned = re.sub(pattern, '', cleaned_name, flags=re.IGNORECASE)
        test_cleaned = test_cleaned.strip(' -_')
        
        # Only keep the change if it results in a reasonable manufacturer name
        # (at least 2 characters and doesn't remove the entire name)
        if len(test_cleaned) >= 2 and test_cleaned != cleaned_name:
            if (len(test_cleaned) >= len(cleaned_name) * 0.4 and  # At least 40% of original length
                not test_cleaned.isdigit() and  # Not just numbers
                len(test_cleaned.strip()) > 1):  # More than 1 character after cleanup
                cleaned_name = test_cleaned
                break
    
    # Final cleanup
    cleaned_name = re.sub(r'\s+', ' ', cleaned_name)  # Multiple spaces to single
    cleaned_name = cleaned_name.strip(' -_()[]{}')     # Remove trailing separators and brackets
    
    # Safety check: don't return empty or very short names
    if len(cleaned_name) < 2:
        return original_name
        
    return cleaned_name

def fetch_all_car_data():
    """
    Fetch all car data from Israeli Ministry of Transportation API
    and save it as JSON in the format: {"manufacturer": ["model1", "model2", ...]}
    """
    
    API_BASE = 'https://data.gov.il/api/3/action/datastore_search'
    RESOURCE_ID = '142afde2-6228-49f9-8a29-9b6c3a0cbe40'
    BATCH_SIZE = 1000
    
    print("🚗 Fetching Israeli car data...")
    print("=" * 50)
    
    # Dictionary to store manufacturer -> models mapping
    car_data = defaultdict(set)
    
    try:
        # First request to get total count
        print("Getting total record count...")
        url = f"{API_BASE}?resource_id={RESOURCE_ID}&limit=1"
        response = requests.get(url)
        response.raise_for_status()
        
        data = response.json()
        if not data['success']:
            raise Exception("API returned error")
            
        total_records = data['result']['total']
        print(f"Found {total_records:,} total records")
        
        # Fetch all data in batches
        processed_records = 0
        
        for offset in range(0, total_records, BATCH_SIZE):
            try:
                print(f"Fetching batch: {offset:,} - {min(offset + BATCH_SIZE, total_records):,}")
                
                url = f"{API_BASE}?resource_id={RESOURCE_ID}&limit={BATCH_SIZE}&offset={offset}"
                response = requests.get(url)
                response.raise_for_status()
                
                batch_data = response.json()
                if not batch_data['success']:
                    print(f"Warning: Batch at offset {offset} failed")
                    continue
                
                # Process records in this batch
                for record in batch_data['result']['records']:
                    # Get manufacturer name (prefer tozeret_nm, fallback to tozar)
                    raw_manufacturer = record.get('tozeret_nm') or record.get('tozar')
                    model = record.get('degem_nm')
                    
                    if raw_manufacturer and model:
                        # Clean manufacturer name to remove country suffixes
                        manufacturer = clean_manufacturer_name(raw_manufacturer)
                        # Add the model to the cleaned manufacturer name
                        car_data[manufacturer].add(model)
                
                processed_records += len(batch_data['result']['records'])
                progress = (processed_records / total_records) * 100
                print(f"Progress: {processed_records:,}/{total_records:,} ({progress:.1f}%)")
                
                # Small delay to be nice to the API
                time.sleep(0.1)
                
            except Exception as e:
                print(f"Error processing batch at offset {offset}: {e}")
                continue
    
    except Exception as e:
        print(f"Error fetching data: {e}")
        return None
    
    # Convert sets to sorted lists for JSON serialization
    print("\nProcessing and organizing data...")
    final_data = {}
    
    for manufacturer in sorted(car_data.keys()):
        # Convert set to sorted list
        models = sorted(list(car_data[manufacturer]))
        final_data[manufacturer] = models
    
    # Print statistics
    total_manufacturers = len(final_data)
    total_models = sum(len(models) for models in final_data.values())
    
    print("\n" + "=" * 50)
    print("📊 DATA SUMMARY")
    print("=" * 50)
    print(f"Total Records Processed: {processed_records:,}")
    print(f"Total Manufacturers: {total_manufacturers:,}")
    print(f"Total Unique Models: {total_models:,}")
    print("=" * 50)
    
    # Show sample data
    print("\n📋 SAMPLE DATA:")
    print("-" * 30)
    sample_count = 0
    for manufacturer, models in final_data.items():
        if sample_count >= 5:  # Show only first 5 manufacturers
            break
        print(f"{manufacturer}: {len(models)} models")
        # Show first 3 models as example
        sample_models = models[:3]
        if len(models) > 3:
            sample_models.append(f"... +{len(models)-3} more")
        print(f"  {sample_models}")
        sample_count += 1
    
    if len(final_data) > 5:
        print(f"... and {len(final_data) - 5} more manufacturers")
    
    return final_data

def save_json(data, filename="israeli_cars_2.json"):
    """Save data to JSON file with Hebrew support"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)
        print(f"\n✅ Data saved successfully to: {filename}")
        print(f"File size: {get_file_size(filename)}")
        return True
    except Exception as e:
        print(f"❌ Error saving JSON: {e}")
        return False

def save_minified_json(data, filename="israeli_cars_minified.json"):
    """Save minified JSON file"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
        print(f"✅ Minified data saved to: {filename}")
        print(f"File size: {get_file_size(filename)}")
        return True
    except Exception as e:
        print(f"❌ Error saving minified JSON: {e}")
        return False

def get_file_size(filename):
    """Get human readable file size"""
    try:
        size = os.path.getsize(filename)
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"
    except:
        return "Unknown"

def main():
    """Main function"""
    import os
    
    print("🇮🇱 Israeli Ministry of Transportation Car Data Fetcher")
    print("Fetching data in Hebrew as provided by the API")
    print("=" * 60)
    
    # Fetch all car data
    car_data = fetch_all_car_data()
    
    if car_data is None:
        print("❌ Failed to fetch data. Exiting.")
        sys.exit(1)
    
    # Save both formatted and minified versions
    print("\n💾 SAVING FILES:")
    print("-" * 20)
    
    # Save formatted JSON
    save_json(car_data, "israeli_cars_2.json")
    
    # Save minified JSON  
    save_minified_json(car_data, "israeli_cars_minified.json")
    
    print("\n🎉 ALL DONE!")
    print("You can now use these JSON files in your dropdown implementation.")
    print("\nExample usage in your code:")
    print("- Select manufacturer: user picks from car_data.keys()")
    print("- Show models: display car_data[selected_manufacturer]")
    
    # Show example of how to use the data
    print(f"\n📝 EXAMPLE JSON STRUCTURE:")
    print("-" * 30)
    # Get first manufacturer as example
    if car_data:
        first_manufacturer = list(car_data.keys())[0]
        first_models = car_data[first_manufacturer][:3]  # First 3 models
        example = {first_manufacturer: first_models}
        print(json.dumps(example, ensure_ascii=False, indent=2))
        if len(car_data[first_manufacturer]) > 3:
            print(f"... (and {len(car_data[first_manufacturer])-3} more models for {first_manufacturer})")

if __name__ == "__main__":
    main()