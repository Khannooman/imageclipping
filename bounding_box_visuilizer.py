"""
Bounding Box Visualizer Utility

This module provides utility functions to draw bounding boxes on PDF pages
and label them with article names after XML generation is complete.
Also crops individual articles from pages based on bounding boxes.
"""

import os
import logging
import xml.etree.ElementTree as ET
from typing import List, Dict, Any, Tuple, Optional
from pathlib import Path
import json
import shutil

from PIL import Image, ImageDraw, ImageFont
from pdf2image import convert_from_path

logger = logging.getLogger(__name__)

class BoundingBoxVisualizer:
    """
    Utility class for visualizing article bounding boxes on PDF pages.
    Draws rectangles around detected articles and labels them with article names.
    Also crops individual articles from pages based on bounding boxes.
    """
    
    def __init__(self):
        """Initialize the BoundingBoxVisualizer."""
        self.colors = [
            (139, 0, 0),      # Dark Red
            (0, 100, 0),      # Dark Green  
            (0, 0, 139),      # Dark Blue
            (184, 134, 11),   # Dark Yellow/Gold
            (139, 0, 139),    # Dark Magenta
            (0, 139, 139),    # Dark Cyan
            (255, 140, 0),    # Dark Orange
            (75, 0, 130),     # Indigo
            (199, 21, 133),   # Medium Violet Red
            (0, 100, 0),      # Dark Green
        ]
        self.line_width = 12
        self.font_size = 40
        self.text_padding = 8
        
    def extract_article_data_from_xml(self, xml_file_path: str) -> Dict[str, Any]:
        """
        Extract article data from XML file.
        
        Args:
            xml_file_path: Path to the XML file
            
        Returns:
            Dictionary containing article data with bounding box and title
        """
        try:
            tree = ET.parse(xml_file_path)
            root = tree.getroot()
            
            # Extract article data
            article_data = {}
            
            # Get article title
            title_elem = root.find('.//title')
            article_data['title'] = title_elem.text if title_elem is not None else "Untitled Article"
            
            # Get bounding box coordinates
            origin_left = root.find('.//origin_left')
            origin_top = root.find('.//origin_top')
            width = root.find('.//width')
            height = root.find('.//height')
            
            if all(elem is not None for elem in [origin_left, origin_top, width, height]):
                article_data['bounding_box'] = {
                    'x': int(origin_left.text),
                    'y': int(origin_top.text),
                    'width': int(width.text),
                    'height': int(height.text)
                }
            else:
                logger.warning(f"Missing bounding box data in {xml_file_path}")
                article_data['bounding_box'] = None
                
            # Get page number
            page_elem = root.find('.//pagenumber')
            article_data['page_number'] = int(page_elem.text) if page_elem is not None else 1
            
            # Get XML filename for reference
            article_data['xml_filename'] = os.path.basename(xml_file_path)
            
            return article_data
            
        except Exception as e:
            logger.error(f"Error parsing XML file {xml_file_path}: {str(e)}")
            return None
    
    def get_all_articles_from_directory(self, xml_directory: str) -> Dict[int, List[Dict[str, Any]]]:
        """
        Get all articles from XML files in a directory, organized by page.
        
        Args:
            xml_directory: Directory containing XML files
            
        Returns:
            Dictionary with page numbers as keys and lists of article data as values
        """
        articles_by_page = {}
        
        try:
            xml_dir = Path(xml_directory)
            if not xml_dir.exists():
                logger.error(f"XML directory does not exist: {xml_directory}")
                return articles_by_page
                
            for xml_file in xml_dir.glob("*.xml"):
                article_data = self.extract_article_data_from_xml(str(xml_file))
                if article_data and article_data['bounding_box']:
                    page_num = article_data['page_number']
                    if page_num not in articles_by_page:
                        articles_by_page[page_num] = []
                    articles_by_page[page_num].append(article_data)
                    
            # Debug logging
            logger.info(f"Articles found on pages: {sorted(articles_by_page.keys())}")
            logger.info(f"Found {sum(len(articles) for articles in articles_by_page.values())} articles across {len(articles_by_page)} pages")
            
            for page_num, articles in articles_by_page.items():
                logger.info(f"Page {page_num}: {len(articles)} articles")
                for i, article in enumerate(articles):
                    bbox = article.get('bounding_box', {})
                    logger.info(f"  Article {i+1}: '{article.get('title', 'Unknown')}' at ({bbox.get('x', 0)}, {bbox.get('y', 0)})")
            
            return articles_by_page
            
        except Exception as e:
            logger.error(f"Error reading articles from directory {xml_directory}: {str(e)}")
            return articles_by_page
    
    def crop_article_from_page(self, page_image: Image.Image, article_data: Dict[str, Any], 
                              output_path: str) -> bool:
        """
        Crop an article from a page image based on bounding box coordinates and save as PDF.
        
        Args:
            page_image: PIL Image of the page
            article_data: Article data with bounding box information
            output_path: Path to save the cropped article PDF (should end with .pdf)
            
        Returns:
            True if cropping was successful, False otherwise
        """
        try:
            bbox = article_data.get('bounding_box')
            if not bbox:
                logger.warning(f"No bounding box data for article: {article_data.get('title', 'Unknown')}")
                return False
            
            # Get bounding box coordinates
            x1, y1 = bbox['x'], bbox['y']
            x2, y2 = x1 + bbox['width'], y1 + bbox['height']
            
            # Ensure coordinates are within image bounds
            img_width, img_height = page_image.size
            x1 = max(0, min(x1, img_width))
            y1 = max(0, min(y1, img_height))
            x2 = max(x1, min(x2, img_width))
            y2 = max(y1, min(y2, img_height))
            
            # Crop the article
            cropped_image = page_image.crop((x1, y1, x2, y2))
            
            # Convert to RGB mode (required for PDF)
            if cropped_image.mode != 'RGB':
                cropped_image = cropped_image.convert('RGB')
            
            # Ensure output directory exists
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            # Save the cropped article as PDF
            cropped_image.save(output_path, "PDF")
            
            logger.info(f"Cropped article '{article_data.get('title', 'Unknown')}' to PDF: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error cropping article as PDF: {str(e)}")
            return False
    
    def create_page_directories_and_crop_articles(self, output_directory: str, 
                                                articles_by_page: Dict[int, List[Dict[str, Any]]],
                                                pdf_images: List[Image.Image]) -> Dict[str, Any]:
        """
        Create page directories and crop articles from pages as PDF files in output directory.
        
        Args:
            output_directory: Output directory for results (separate from input)
            articles_by_page: Dictionary of articles organized by page
            pdf_images: List of PDF page images
            
        Returns:
            Dictionary with cropping results
        """
        cropping_results = {
            "success": True,
            "page_directories": {},
            "cropped_articles": {},
            "errors": []
        }
        
        try:
            for page_num, articles in articles_by_page.items():
                if page_num > len(pdf_images):
                    logger.warning(f"Page {page_num} not found in PDF (max pages: {len(pdf_images)})")
                    cropping_results["errors"].append(f"Page {page_num} not found in PDF (max pages: {len(pdf_images)})")
                    continue
                
                # Create page directory in output directory
                page_dir = os.path.join(output_directory, f"page_{page_num:03d}")
                os.makedirs(page_dir, exist_ok=True)
                cropping_results["page_directories"][page_num] = page_dir
                
                # Get the corresponding PDF page image
                page_image = pdf_images[page_num - 1]  # Convert to 0-based index
                
                # Crop each article from the page
                page_articles = []
                for i, article in enumerate(articles):
                    # Create cropped article filename (changed to .pdf extension)
                    clean_title = article.get('title', 'untitled').replace(' ', '_').replace('/', '_')[:30]
                    article_filename = f"article_{i+1:03d}_{clean_title}.pdf"
                    article_path = os.path.join(page_dir, article_filename)
                    
                    # Crop the article and save as PDF
                    if self.crop_article_from_page(page_image, article, article_path):
                        page_articles.append({
                            "article_index": i + 1,
                            "title": article.get('title', 'Untitled Article'),
                            "cropped_pdf_path": article_path,
                            "xml_filename": article.get('xml_filename', ''),
                            "bounding_box": article.get('bounding_box')
                        })
                    else:
                        error_msg = f"Failed to crop article {i+1} from page {page_num}"
                        cropping_results["errors"].append(error_msg)
                        logger.error(error_msg)
                
                cropping_results["cropped_articles"][page_num] = page_articles
                logger.info(f"Created page directory {page_dir} with {len(page_articles)} cropped article PDFs")
            
            return cropping_results
            
        except Exception as e:
            logger.error(f"Error creating page directories and cropping articles: {str(e)}")
            cropping_results["success"] = False
            cropping_results["errors"].append(str(e))
            return cropping_results
    
    def copy_xml_files_to_page_directories(self, xml_directory: str, 
                                         articles_by_page: Dict[int, List[Dict[str, Any]]],
                                         output_directory: str) -> Dict[str, Any]:
        """
        Copy XML files to their respective page directories in output directory.
        
        Args:
            xml_directory: Source directory containing XML files (unchanged)
            articles_by_page: Dictionary of articles organized by page
            output_directory: Output directory for results
            
        Returns:
            Dictionary with file copy results
        """
        copy_results = {
            "success": True,
            "copied_files": {},
            "errors": []
        }
        
        try:
            for page_num, articles in articles_by_page.items():
                page_dir = os.path.join(output_directory, f"page_{page_num:03d}")
                
                if not os.path.exists(page_dir):
                    logger.warning(f"Page directory {page_dir} does not exist")
                    continue
                
                copied_files = []
                for article in articles:
                    xml_filename = article.get('xml_filename')
                    if xml_filename:
                        source_path = os.path.join(xml_directory, xml_filename)
                        dest_path = os.path.join(page_dir, xml_filename)
                        
                        if os.path.exists(source_path):
                            try:
                                # Copy XML file to page directory (preserving original)
                                shutil.copy2(source_path, dest_path)
                                copied_files.append(xml_filename)
                                logger.info(f"Copied {xml_filename} to {page_dir}")
                            except Exception as e:
                                error_msg = f"Failed to copy {xml_filename}: {str(e)}"
                                copy_results["errors"].append(error_msg)
                                logger.error(error_msg)
                        else:
                            error_msg = f"Source XML file not found: {source_path}"
                            copy_results["errors"].append(error_msg)
                            logger.warning(error_msg)
                
                copy_results["copied_files"][page_num] = copied_files
            
            return copy_results
            
        except Exception as e:
            logger.error(f"Error copying XML files: {str(e)}")
            copy_results["success"] = False
            copy_results["errors"].append(str(e))
            return copy_results
    
    def draw_bounding_boxes_on_image(self, image: Image.Image, articles: List[Dict[str, Any]], 
                                    page_number: int) -> Image.Image:
        """
        Draw bounding boxes and labels on an image.
        
        Args:
            image: PIL Image to draw on
            articles: List of article data dictionaries
            page_number: Page number for logging
            
        Returns:
            PIL Image with bounding boxes and labels drawn
        """
        try:
            # Create a copy of the image to draw on
            img_with_boxes = image.copy()
            draw = ImageDraw.Draw(img_with_boxes)
            
            # Try to load a font, fall back to default if not available
            try:
                font = ImageFont.truetype("arial.ttf", self.font_size)
            except:
                try:
                    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", self.font_size)
                except:
                    font = ImageFont.load_default()
            
            for i, article in enumerate(articles):
                if not article.get('bounding_box'):
                    continue
                    
                bbox = article['bounding_box']
                title = article.get('title', 'Untitled Article')
                
                # Get color for this article
                color = self.colors[i % len(self.colors)]
                
                # Draw bounding box rectangle
                x1, y1 = bbox['x'], bbox['y']
                x2, y2 = x1 + bbox['width'], y1 + bbox['height']
                
                # Draw rectangle
                draw.rectangle([x1, y1, x2, y2], outline=color, width=self.line_width)
                
                # Prepare text label
                label_text = f"{i+1}. {title}"
                
                # Calculate text position (above the bounding box)
                text_bbox = draw.textbbox((0, 0), label_text, font=font)
                text_width = text_bbox[2] - text_bbox[0]
                text_height = text_bbox[3] - text_bbox[1]
                
                # Position text above the bounding box
                text_x = x1
                text_y = max(0, y1 - text_height - self.text_padding)
                
                # Draw text background
                draw.rectangle([
                    text_x, text_y,
                    text_x + text_width + self.text_padding * 2,
                    text_y + text_height + self.text_padding * 2
                ], fill=color)
                
                # Draw text
                draw.text((text_x + self.text_padding, text_y + self.text_padding), 
                         label_text, fill=(255, 255, 255), font=font)
                
                logger.info(f"Page {page_number}: Drew bounding box for article '{title}' at ({x1}, {y1}) to ({x2}, {y2})")
            
            return img_with_boxes
            
        except Exception as e:
            logger.error(f"Error drawing bounding boxes on page {page_number}: {str(e)}")
            return image
    
    def convert_pdf_to_images(self, pdf_path: str, dpi: int = 500) -> List[Image.Image]:
        """
        Convert PDF to images for processing.
        
        Args:
            pdf_path: Path to the PDF file
            dpi: Resolution for conversion
            
        Returns:
            List of PIL Images
        """
        try:
            logger.info(f"Converting PDF to images: {pdf_path}")
            images = convert_from_path(pdf_path, dpi=dpi)
            logger.info(f"Converted PDF to {len(images)} images")
            return images
        except Exception as e:
            logger.error(f"Error converting PDF to images: {str(e)}")
            raise
    
    def create_labeled_pdf(self, pdf_path: str, articles_by_page: Dict[int, List[Dict[str, Any]]],
                          output_path: str) -> bool:
        """
        Create a labeled PDF with bounding boxes drawn on it in output directory.
        
        Args:
            pdf_path: Path to the original PDF file (unchanged)
            articles_by_page: Dictionary of articles organized by page
            output_path: Path to save the labeled PDF in output directory
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Convert PDF to images
            pdf_images = self.convert_pdf_to_images(pdf_path)
            
            # Debug logging
            logger.info(f"Articles found on pages: {sorted(articles_by_page.keys())}")
            logger.info(f"Total PDF pages: {len(pdf_images)}")
            
            # Create labeled images for ALL pages (maintain original page order)
            labeled_images = []
            
            # Process ALL pages in order, not just pages with articles
            for page_idx in range(len(pdf_images)):
                page_num = page_idx + 1  # Convert to 1-based page number
                page_image = pdf_images[page_idx]
                
                # Check if this page has articles
                if page_num in articles_by_page:
                    articles = articles_by_page[page_num]
                    # Draw bounding boxes on the page
                    labeled_image = self.draw_bounding_boxes_on_image(page_image, articles, page_num)
                    logger.info(f"Added bounding boxes to page {page_num} with {len(articles)} articles")
                else:
                    # No articles on this page, use original image
                    labeled_image = page_image
                    logger.info(f"No articles on page {page_num}, using original image")
                
                labeled_images.append(labeled_image)
            
            # Save as PDF (convert images back to PDF)
            if labeled_images:
                labeled_images[0].save(output_path, "PDF", save_all=True, 
                                     append_images=labeled_images[1:])
                logger.info(f"Created labeled PDF with {len(labeled_images)} pages: {output_path}")
                return True
            else:
                logger.warning("No images to save")
                return False
                
        except Exception as e:
            logger.error(f"Error creating labeled PDF: {str(e)}")
            return False
    
    def create_summary_report(self, output_directory: str, articles_by_page: Dict[int, List[Dict[str, Any]]],
                            cropping_results: Dict[str, Any], copy_results: Dict[str, Any]) -> str:
        """
        Create a summary report of all articles and processing results.
        
        Args:
            output_directory: Output directory for results
            articles_by_page: Dictionary of articles organized by page
            cropping_results: Results from article cropping
            copy_results: Results from XML file copying
            
        Returns:
            Path to the summary report file
        """
        try:
            output_path = os.path.join(output_directory, "processing_summary.json")
            
            # Create summary data
            summary = {
                "output_directory": output_directory,
                "total_pages": len(articles_by_page),
                "total_articles": sum(len(articles) for articles in articles_by_page.values()),
                "articles_by_page": articles_by_page,
                "page_directories": cropping_results.get("page_directories", {}),
                "cropped_articles": cropping_results.get("cropped_articles", {}),
                "copied_xml_files": copy_results.get("copied_files", {}),
                "processing_results": {
                    "cropping_success": cropping_results.get("success", False),
                    "copy_success": copy_results.get("success", False),
                    "cropping_errors": cropping_results.get("errors", []),
                    "copy_errors": copy_results.get("errors", [])
                },
                "structure": {
                    "main_directory": output_directory,
                    "page_directories": [f"page_{i:03d}" for i in sorted(articles_by_page.keys())],
                    "labeled_pdf": "labeled_document.pdf",
                    "summary_report": "processing_summary.json"
                },
                "file_formats": {
                    "cropped_articles": "PDF",
                    "labeled_document": "PDF",
                    "xml_files": "XML"
                }
            }
            
            # Save summary to JSON file
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(summary, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Created summary report: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Error creating summary report: {str(e)}")
            raise


def visualize_articles_after_processing(input_directory: str, output_directory: str = None) -> Dict[str, Any]:
    """
    Main function to visualize articles after XML generation is complete.
    Creates a separate output directory and preserves the input directory.
    
    Args:
        input_directory: Directory containing the processed files 
                        (should contain PDF and xml/ subdirectory) - UNCHANGED
        output_directory: Directory for results (optional, will be created automatically)
    
    Returns:
        Dictionary with visualization results
    """
    try:
        visualizer = BoundingBoxVisualizer()
        
        # Create output directory if not provided
        if output_directory is None:
            input_path = Path(input_directory)
            output_directory = str(input_path.parent / f"{input_path.name}_visualized")
        
        # Create output directory
        os.makedirs(output_directory, exist_ok=True)
        logger.info(f"Created output directory: {output_directory}")
        
        # Find PDF file in input directory
        pdf_files = list(Path(input_directory).glob("*.pdf"))
        if not pdf_files:
            raise FileNotFoundError(f"No PDF file found in {input_directory}")
        
        pdf_path = str(pdf_files[0])
        
        # Find XML directory in input
        xml_directory = os.path.join(input_directory, "XMLs")
        if not os.path.exists(xml_directory):
            raise FileNotFoundError(f"XML directory not found: {xml_directory}")
        
        # Get all articles from XML files
        articles_by_page = visualizer.get_all_articles_from_directory(xml_directory)
        
        if not articles_by_page:
            logger.warning("No articles found in XML files")
            return {
                "success": False,
                "error": "No articles found in XML files",
                "input_directory": input_directory,
                "output_directory": output_directory
            }
        
        # Convert PDF to images
        pdf_images = visualizer.convert_pdf_to_images(pdf_path)
        
        # Create page directories and crop articles as PDFs in output directory
        cropping_results = visualizer.create_page_directories_and_crop_articles(
            output_directory, articles_by_page, pdf_images
        )
        
        # Copy XML files to page directories in output directory
        copy_results = visualizer.copy_xml_files_to_page_directories(
            xml_directory, articles_by_page, output_directory
        )
        
        # Create labeled PDF in output directory
        labeled_pdf_path = os.path.join(output_directory, "labeled_document.pdf")
        pdf_creation_success = visualizer.create_labeled_pdf(
            pdf_path, articles_by_page, labeled_pdf_path
        )
        
        # Create summary report in output directory
        summary_path = visualizer.create_summary_report(
            output_directory, articles_by_page, cropping_results, copy_results
        )
        
        return {
            "success": True,
            "input_directory": input_directory,  # Original unchanged
            "output_directory": output_directory,  # New results directory
            "labeled_pdf": labeled_pdf_path if pdf_creation_success else None,
            "summary_report": summary_path,
            "page_directories": cropping_results.get("page_directories", {}),
            "cropped_articles": cropping_results.get("cropped_articles", {}),
            "total_pages": len(articles_by_page),
            "total_articles": sum(len(articles) for articles in articles_by_page.values()),
            "cropping_success": cropping_results.get("success", False),
            "copy_success": copy_results.get("success", False),
            "errors": cropping_results.get("errors", []) + copy_results.get("errors", []),
            "article_format": "PDF"
        }
        
    except Exception as e:
        logger.error(f"Error in visualize_articles_after_processing: {str(e)}")
        return {
            "success": False,
            "error": str(e),
            "input_directory": input_directory,
            "output_directory": output_directory if output_directory else "Not created"
        }


if __name__ == "__main__":
    input_directory = "Documnet-2"
    output_directory = "Document-2-processed"
    visualize_articles_after_processing(input_directory, output_directory)
