import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

def update_page_numbers_in_xml():
    """
    Update the pagenumber tag in all XML files to match the page number in their filename.
    Files are named like 'page001_article_001.xml' and should have <pagenumber>1</pagenumber>
    """
    
    # Define the directories to process
    directories = [
        "Document-1/XMLs",
        "Documnet-2/XMLs"  # Note: there's a typo in the folder name
    ]
    
    total_files = 0
    updated_files = 0
    
    for directory in directories:
        if not os.path.exists(directory):
            print(f"Directory {directory} does not exist, skipping...")
            continue
            
        print(f"\nProcessing directory: {directory}")
        
        # Get all XML files in the directory
        xml_files = [f for f in os.listdir(directory) if f.endswith('.xml')]
        
        for xml_file in xml_files:
            total_files += 1
            file_path = os.path.join(directory, xml_file)
            
            # Extract page number from filename
            # Pattern: page001_article_001.xml -> page number is 1
            match = re.match(r'page(\d+)_article_\d+\.xml', xml_file)
            
            if not match:
                print(f"  Skipping {xml_file}: filename doesn't match expected pattern")
                continue
                
            page_number = int(match.group(1))
            
            try:
                # Parse the XML file
                tree = ET.parse(file_path)
                root = tree.getroot()
                
                # Find the pagenumber element
                pagenumber_elem = root.find('.//pagenumber')
                
                if pagenumber_elem is not None:
                    current_page = pagenumber_elem.text
                    
                    # Update the page number if it's different
                    if current_page != str(page_number):
                        pagenumber_elem.text = str(page_number)
                        
                        # Write the updated XML back to the file
                        tree.write(file_path, encoding='utf-8', xml_declaration=True)
                        
                        print(f"  Updated {xml_file}: {current_page} -> {page_number}")
                        updated_files += 1
                    else:
                        print(f"  {xml_file}: already correct ({page_number})")
                else:
                    print(f"  Warning: {xml_file}: no pagenumber element found")
                    
            except ET.ParseError as e:
                print(f"  Error parsing {xml_file}: {e}")
            except Exception as e:
                print(f"  Error processing {xml_file}: {e}")
    
    print(f"\nSummary:")
    print(f"  Total files processed: {total_files}")
    print(f"  Files updated: {updated_files}")

if __name__ == "__main__":
    update_page_numbers_in_xml()
