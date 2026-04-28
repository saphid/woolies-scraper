import json
import os
import asyncio
from playwright.async_api import async_playwright
import sqlite3
import pathlib
import datetime
import argparse
from dateutil.relativedelta import relativedelta

# Path to a local Zen/Firefox cookies.sqlite file.
# Set this with ZEN_COOKIES_PATH rather than committing a machine-specific path.
ZEN_COOKIES_PATH = os.environ.get("ZEN_COOKIES_PATH")

async def extract_zen_cookies():
    """Extract cookies from Zen browser's Firefox profile"""
    if not ZEN_COOKIES_PATH:
        raise EnvironmentError("Set ZEN_COOKIES_PATH to your Zen/Firefox cookies.sqlite path")

    cookie_path = pathlib.Path(ZEN_COOKIES_PATH)
    
    if not cookie_path.exists():
        raise FileNotFoundError(f"Could not find Zen browser cookies at: {cookie_path}")
    
    print(f"Found cookies at: {cookie_path}")
    
    # Connect to the SQLite database
    # Create a temporary copy to avoid locking issues if browser is running
    temp_path = "temp_cookies.sqlite"
    with open(temp_path, 'wb') as f:
        f.write(cookie_path.read_bytes())
    
    conn = sqlite3.connect(temp_path)
    cursor = conn.cursor()
    
    # Extract cookies for woolworths.com.au
    cursor.execute(
        "SELECT name, value, host, path, expiry FROM moz_cookies WHERE host LIKE '%woolworths.com.au%'"
    )
    
    cookies = []
    for name, value, host, path, expiry in cursor.fetchall():
        cookies.append({
            "name": name,
            "value": value,
            "domain": host,
            "path": path,
            "expires": expiry,
            "httpOnly": False,
            "secure": True
        })
    
    conn.close()
    os.remove(temp_path)
    
    print(f"Extracted {len(cookies)} cookies for woolworths.com.au")
    return cookies

async def scrape_woolworths_history(days=None, weeks=None, months=None, debug=False):
    """Main function to scrape Woolworths shopping history
    
    Args:
        days (int, optional): Number of days to go back in history
        weeks (int, optional): Number of weeks to go back in history
        months (int, optional): Number of months to go back in history
        debug (bool, optional): Enable debug mode with additional screenshots
    """
    print("Starting scrape_woolworths_history function")
    
    # Calculate cutoff date if any time period is specified
    cutoff_date = None
    if any(param is not None for param in [days, weeks, months]):
        cutoff_date = datetime.datetime.now()
        if days:
            cutoff_date -= datetime.timedelta(days=days)
        if weeks:
            cutoff_date -= datetime.timedelta(weeks=weeks)
        if months:
            cutoff_date -= relativedelta(months=months)
        print(f"Will only process shops after: {cutoff_date.strftime('%Y-%m-%d')}")
    else:
        print("No time limit specified, will process all available shops")
    
    # Create a screenshots directory with timestamp
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    screenshots_dir = f"screenshots_{timestamp}"
    os.makedirs(screenshots_dir, exist_ok=True)
    print(f"Created screenshots directory: {screenshots_dir}")
    
    # Helper function to save screenshots to the timestamped directory
    def save_screenshot(page, filename, force=False):
        # Only save screenshot if in debug mode or forced (for errors)
        if debug or force:
            filepath = os.path.join(screenshots_dir, filename)
            return page.screenshot(path=filepath)
        # Return a resolved promise when not taking a screenshot
        # to avoid "NoneType can't be used in 'await' expression" error
        return asyncio.sleep(0)  # This returns a coroutine that resolves immediately
    
    async with async_playwright() as p:
        print("Launching browser")
        # Launch browser
        browser = await p.firefox.launch(headless=False)
        context = await browser.new_context()
        
        print("Extracting cookies")
        # Add cookies for authentication
        cookies = await extract_zen_cookies()
        print(f"Adding {len(cookies)} cookies to browser context")
        await context.add_cookies(cookies)
        
        # Create a new page
        page = await context.new_page()
        
        # Helper function to close the cart panel if it appears
        async def close_cart_panel_if_visible():
            try:
                # Check if the cart panel is visible
                cart_panel = page.locator("aside#right-panel")
                if await cart_panel.count() > 0 and await cart_panel.is_visible():
                    print("Cart panel is visible, attempting to close it")
                    # Try to click the close button
                    close_button = page.locator("button.button.heading-button.secondary i.iconAct-Close_Cancel")
                    if await close_button.count() > 0:
                        await close_button.click()
                        print("Clicked close button on cart panel")
                        # Wait for the panel to disappear
                        await page.wait_for_timeout(1000)
                    else:
                        print("Close button not found on cart panel")
                        # Try clicking on the mask to close it
                        mask = page.locator("div.mask.is-masked")
                        if await mask.count() > 0:
                            await mask.click()
                            print("Clicked on mask to close cart panel")
                            await page.wait_for_timeout(1000)
            except Exception as e:
                print(f"Error checking/closing cart panel: {e}")
        
        print("Navigating to Woolworths my lists page")
        # Navigate to the my lists page
        await page.goto("https://www.woolworths.com.au/shop/mylists")
        print("Page loaded")
        await save_screenshot(page, "mylists_page.png")
        
        # Check for and close cart panel if it appears
        await close_cart_panel_if_visible()
        
        print("Waiting for 'View shops' link to appear...")
        try:
            # Wait for the "View shops" link to appear with a timeout
            await page.wait_for_selector("a[aria-labelledby='past_shops_title']", timeout=20000)
            print("'View shops' link appeared")
            # Take a screenshot
            await save_screenshot(page, "view_shops_link_appeared.png")
        except Exception as e:
            print(f"ERROR: Timeout waiting for 'View shops' link: {e}")
            await save_screenshot(page, "debug_viewshops_timeout.png", force=True)
            print(f"Saved screenshot to {screenshots_dir}/debug_viewshops_timeout.png")
            raise Exception("Could not find 'View shops' link after waiting. Check the screenshot.")
        
        # Check for and close cart panel if it appears
        await close_cart_panel_if_visible()
        
        print("Looking for 'View shops' link")
        # Use locator instead of query_selector
        view_shops_locator = page.locator("a[aria-labelledby='past_shops_title']")
        if await view_shops_locator.count() > 0:
            print("Found 'View shops' link, clicking it")
            # Click on "View shops" link
            await view_shops_locator.click()
        else:
            print("WARNING: Could not find 'View shops' link")
            # Take a screenshot to see what's on the page
            await save_screenshot(page, "debug_mylists_page.png", force=True)
            print(f"Saved screenshot to {screenshots_dir}/debug_mylists_page.png")
            raise Exception("Could not find 'View shops' link. Check the screenshot.")
        
        # Check for and close cart panel if it appears
        await close_cart_panel_if_visible()
        
        print("Waiting for product list to load")
        try:
            # Wait for page to load with timeout
            await page.wait_for_selector(".product-list-item-title", timeout=10000)
            print("Product list loaded successfully")
            # take a screenshot
            await save_screenshot(page, "product_list_loaded.png")
        except Exception as e:
            print(f"ERROR: Timeout waiting for product list: {e}")
            await save_screenshot(page, "debug_timeout.png", force=True)
            print(f"Saved screenshot to {screenshots_dir}/debug_timeout.png")
            # Try to continue anyway
        
        # Take a screenshot of the page at this point
        await save_screenshot(page, "past_shops_page.png")
        
        print("Looking for shop dates")
        # Get all shop dates using locator
        shop_dates_locator = page.locator(".nav-list-item-title")
        shop_dates_count = await shop_dates_locator.count()
        print(f"Found {shop_dates_count} shop dates")
        
        if shop_dates_count == 0:
            print("WARNING: No shop dates found")
            # Try to get the page content to see what's there
            content = await page.content()
            with open(os.path.join(screenshots_dir, "page_content.html"), "w", encoding="utf-8") as f:
                f.write(content)
            print(f"Saved page content to {screenshots_dir}/page_content.html")
            
            # Try to find any navigation elements
            nav_elements_locator = page.locator("nav, .nav, .navigation")
            nav_count = await nav_elements_locator.count()
            print(f"Navigation elements found: {nav_count}")
            for i in range(nav_count):
                text = await nav_elements_locator.nth(i).text_content()
                print(f"Nav {i}: {text[:100]}...")
        
        # Initialize data structure
        shopping_history = {}
        
        # Process each shop date
        for i in range(shop_dates_count):
            try:
                # Check for and close cart panel if it appears
                await close_cart_panel_if_visible()
                
                # Get the date text
                date_element = shop_dates_locator.nth(i)
                date_text = await date_element.text_content()
                date_text = date_text.strip()
                print(f"Processing shop date {i+1}/{shop_dates_count}: {date_text}")
                
                # Check if this date is before our cutoff date
                if cutoff_date:
                    try:
                        # Try to parse the date text
                        # Woolworths format is typically like "9th June 2023" or "25th   Apr   2025" or "20th Sept 2024"
                        # Remove ordinal indicators (st, nd, rd, th)
                        clean_date_text = date_text.replace('st', '').replace('nd', '').replace('rd', '').replace('th', '')
                        # Normalize whitespace (replace multiple spaces with single space)
                        clean_date_text = ' '.join(clean_date_text.split())
                        
                        # Handle non-standard month abbreviations
                        month_mapping = {
                            'Jan': 'January', 'Feb': 'February', 'Mar': 'March', 'Apr': 'April',
                            'May': 'May', 'Jun': 'June', 'Jul': 'July', 'Aug': 'August',
                            'Sept': 'September', 'Sep': 'September', 'Oct': 'October',
                            'Nov': 'November', 'Dec': 'December'
                        }
                        
                        # Split the date parts
                        date_parts = clean_date_text.split()
                        if len(date_parts) == 3:
                            day, month, year = date_parts
                            # Check if month needs to be standardized
                            if month in month_mapping:
                                month = month_mapping[month]
                            # Reconstruct the date string
                            clean_date_text = f"{day} {month} {year}"
                        
                        # Try parsing with full month name
                        try:
                            shop_date = datetime.datetime.strptime(clean_date_text, "%d %B %Y")
                        except ValueError:
                            # If that fails, try with standard abbreviated month name
                            shop_date = datetime.datetime.strptime(clean_date_text, "%d %b %Y")
                        
                        if shop_date < cutoff_date:
                            print(f"Shop date {date_text} is before cutoff date {cutoff_date.strftime('%Y-%m-%d')}, skipping")
                            continue
                    except Exception as e:
                        print(f"WARNING: Could not parse date '{date_text}': {e}")
                        print("Will process this shop anyway")
                
                # Click on the date to load items
                print(f"Clicking on date: {date_text}")
                await date_element.click()
                
                # Check for and close cart panel if it appears after clicking
                await close_cart_panel_if_visible()
                
                # Take a screenshot right after clicking to see what's happening
                await save_screenshot(page, f"after_click_date_{i}.png")
                
                # Check if there are multiple shops for this date
                print("Checking if there are multiple shops for this date...")
                multiple_shops_locator = page.locator(".shop-list-item, .shop-list-item-title, [class*='shop-list']")
                multiple_shops_count = await multiple_shops_locator.count()
                
                if multiple_shops_count > 0:
                    print(f"Found {multiple_shops_count} shops for date {date_text}")
                    
                    # Take a screenshot of the multiple shops list
                    await save_screenshot(page, f"multiple_shops_{i}.png")
                    
                    # Process each shop for this date
                    for shop_idx in range(multiple_shops_count):
                        shop_element = multiple_shops_locator.nth(shop_idx)
                        shop_text = await shop_element.text_content()
                        shop_text = shop_text.strip()
                        print(f"Processing shop {shop_idx+1}/{multiple_shops_count} for date {date_text}: {shop_text}")
                        
                        # Click on the shop to load its items
                        print(f"Clicking on shop: {shop_text}")
                        await shop_element.click()
                        
                        # Check for and close cart panel if it appears after clicking
                        await close_cart_panel_if_visible()
                        
                        # Wait for the shop details to load
                        await process_shop_items(page, f"{date_text} - {shop_text}", shopping_history, i, shop_idx, save_screenshot, screenshots_dir, debug)
                else:
                    # No multiple shops, just a single shop for this date
                    print(f"Single shop for date {date_text}")
                    
                    # Wait for the date header to appear first
                    print(f"Waiting for date header to appear: {date_text}")
                    try:
                        date_header_locator = page.locator("h2.details-title")
                        await date_header_locator.wait_for(timeout=10000)
                        header_text = await date_header_locator.text_content()
                        print(f"Date header loaded: {header_text}")
                        
                        # Process the items for this shop
                        await process_shop_items(page, date_text, shopping_history, i, None, save_screenshot, screenshots_dir, debug)
                    except Exception as e:
                        print(f"ERROR: Timeout waiting for date header for {date_text}: {e}")
                        await save_screenshot(page, f"debug_header_timeout_{i}.png", force=True)
                        print(f"Saved screenshot to {screenshots_dir}/debug_header_timeout_{i}.png")
                        continue  # Skip this date and try the next one
            
            except Exception as e:
                print(f"ERROR processing date {i}: {e}")
                await save_screenshot(page, f"error_date_{i}.png", force=True)
                print(f"Saved screenshot to {screenshots_dir}/error_date_{i}.png")

        # Save complete shopping history to JSON file
        json_path = os.path.join(screenshots_dir, "woolworths_shopping_history_complete.json")
        print(f"Saving complete shopping history to JSON file: {json_path}")
        with open(json_path, "w") as f:
            json.dump(shopping_history, f, indent=2)
        
        print("Closing browser")
        await browser.close()
        
        return shopping_history

async def process_shop_items(page, shop_identifier, shopping_history, date_index, shop_index=None, save_screenshot=None, screenshots_dir=None, debug=False):
    """Process and extract items for a specific shop"""
    shop_suffix = f"_{shop_index}" if shop_index is not None else ""
    index_str = f"{date_index}{shop_suffix}"
    
    # Wait for product list to load
    print(f"Waiting for product list to load for {shop_identifier}")
    try:
        # First, check if there are placeholder elements (ghost items)
        print("Checking for placeholder/ghost items...")
        
        # Based on the CSS, look for elements with class containing "ghost"
        ghost_selectors = [
            ".list-item-container-ghost",
            ".list-item-ghost",
            ".list-item-ghost-sf",
            "[class*='ghost']",
            "[class*='placeholder']",
            "[class*='skeleton']"
        ]
        
        # Check which ghost selector works
        ghost_selector = None
        for selector in ghost_selectors:
            ghost_locator = page.locator(selector)
            ghost_count = await ghost_locator.count()
            if ghost_count > 0:
                ghost_selector = selector
                print(f"Found {ghost_count} ghost/placeholder items with selector: {selector}")
                break
        
        if ghost_selector:
            print(f"Waiting for ghost/placeholder items to disappear: {ghost_selector}")
            try:
                # Wait for ghost/placeholder items to disappear
                await page.wait_for_function(
                    f"document.querySelectorAll('{ghost_selector}').length === 0 || " +
                    f"!document.querySelectorAll('{ghost_selector}')[0].offsetParent",  # Check if hidden
                    timeout=15000
                )
                print("Ghost/placeholder items have disappeared")
            except Exception as e:
                print(f"WARNING: Timeout waiting for ghost/placeholder items to disappear: {e}")
                # Continue anyway as the content might have loaded
        
        # Now wait for actual product items with content
        print("Waiting for product items with content...")
        
        # Wait for product list items to appear
        product_title_locator = page.locator(".product-list-item-title")
        await product_title_locator.first.wait_for(timeout=10000)
        
        # Additional check to ensure content is loaded (not empty)
        await page.wait_for_function("""
            document.querySelector('.product-list-item-title') && 
            document.querySelector('.product-list-item-title').textContent.trim().length > 0
        """, timeout=5000)
        
        print("Product list loaded successfully")
        
        # Take a screenshot of the loaded content
        await save_screenshot(page, f"loaded_products_{index_str}.png")
        if debug:
            print(f"Saved screenshot to {screenshots_dir}/loaded_products_{index_str}.png")
        
    except Exception as e:
        print(f"ERROR: Timeout waiting for product list for {shop_identifier}: {e}")
        await save_screenshot(page, f"debug_timeout_{index_str}.png", force=True)
        print(f"Saved screenshot to {screenshots_dir}/debug_timeout_{index_str}.png")
        return  # Skip this shop and try the next one
    
    # Extract items
    print("Extracting product items")
    items = []
    product_elements_locator = page.locator(".product-list--tile")
    product_count = await product_elements_locator.count()
    print(f"Found {product_count} products")
    
    # Track if we've found any unknown products
    unknown_products_found = False
    
    for j in range(product_count):
        print(f"Processing product {j+1}/{product_count}")
        product = product_elements_locator.nth(j)
        
        # Wait for this specific product to have content
        try:
            # Wait for the product title to be visible and have content
            name_locator = product.locator(".product-list-item-title")
            if await name_locator.count() > 0:
                # Wait for the title to have content (not empty)
                await page.wait_for_function(
                    """(element) => {
                        return element.textContent && element.textContent.trim().length > 0;
                    }""",
                    arg=await name_locator.element_handle(),
                    timeout=5000
                )
                print(f"Product {j+1} title loaded successfully")
            else:
                print(f"WARNING: Product {j+1} has no title element")
        except Exception as e:
            print(f"WARNING: Timeout waiting for product {j+1} title to load: {e}")
            # Continue anyway and try to extract what we can
        
        # Extract item details using locators
        name_locator = product.locator(".product-list-item-title")
        price_locator = product.locator(".product-tile-price")
        price_per_unit_locator = product.locator(".price-per-cup")
        image_locator = product.locator(".product-list-item-image")
        
        # Get text and attributes
        name = await name_locator.text_content() if await name_locator.count() > 0 else "Unknown"
        price_full = await price_locator.text_content() if await price_locator.count() > 0 else "Unknown"
        price_per_unit = await price_per_unit_locator.text_content() if await price_per_unit_locator.count() > 0 else "Unknown"
        url = await name_locator.get_attribute("href") if await name_locator.count() > 0 else ""
        image_url = await image_locator.get_attribute("src") if await image_locator.count() > 0 else ""
        
        # Clean up the price to extract just the main price
        price = price_full.strip()
        if price.startswith("$") and "$" in price[1:]:
            # If there are multiple $ signs, take only the first price
            price = price.split("$", 2)[1]
            price = f"${price}"
        
        print(f"Product: {name.strip()[:30]}... Price: {price}")
        
        # Check for "Unknown" products and capture debug info
        if name.strip() == "Unknown" and price == "Unknown":
            print(f"ERROR: Found Unknown product at index {j}")
            unknown_products_found = True
            
            # Try to get HTML of the product element
            try:
                product_html = await page.evaluate("element => element.outerHTML", product)
                html_path = os.path.join(screenshots_dir, f"unknown_product_{index_str}_{j}.html")
                with open(html_path, "w", encoding="utf-8") as f:
                    f.write(product_html)
                print(f"Saved unknown product HTML to {html_path}")
            except Exception as e:
                print(f"Failed to save product HTML: {e}")
        
        # Add to items list
        items.append({
            "name": name.strip(),
            "price": price,
            "price_per_unit": price_per_unit.strip(),
            "url": url,
            "image_url": image_url
        })
    
    # If any unknown products were found, save the entire page HTML and screenshot
    if unknown_products_found:
        print(f"ERROR: Found Unknown products in {shop_identifier}, saving full page data")
        
        # Save full page screenshot
        full_page_screenshot = os.path.join(screenshots_dir, f"unknown_products_full_page_{index_str}.png")
        await page.screenshot(path=full_page_screenshot, full_page=True)
        print(f"Saved full page screenshot to {full_page_screenshot}")
        
        # Save full page HTML
        try:
            full_page_html = await page.content()
            full_html_path = os.path.join(screenshots_dir, f"unknown_products_full_page_{index_str}.html")
            with open(full_html_path, "w", encoding="utf-8") as f:
                f.write(full_page_html)
            print(f"Saved full page HTML to {full_html_path}")
        except Exception as e:
            print(f"Failed to save full page HTML: {e}")
    
    # Add to shopping history
    shopping_history[shop_identifier] = items
    print(f"Added {len(items)} items for {shop_identifier}")
    
    # Create a safe filename from the shop identifier
    # Clean up the shop identifier for use in filename
    safe_filename = shop_identifier.replace("/", "-").replace(":", "-")
    # Replace multiple spaces with a single underscore and remove any remaining spaces
    safe_filename = "_".join(word for word in safe_filename.split())
    
    # Add a unique suffix based on the index to prevent overwriting
    # This ensures shops from the same date get different filenames
    safe_filename = f"{safe_filename}_{index_str}"
    
    # Save individual JSON file for this shop
    shop_json_path = os.path.join(screenshots_dir, f"shop_{safe_filename}.json")
    print(f"Saving shop data to individual JSON file: {shop_json_path}")
    with open(shop_json_path, "w") as f:
        json.dump(items, f, indent=2)
    
    return items

if __name__ == "__main__":
    # Set up command line argument parsing
    parser = argparse.ArgumentParser(description='Scrape Woolworths shopping history')
    parser.add_argument('--days', type=int, help='Number of days to go back in history')
    parser.add_argument('--weeks', type=int, help='Number of weeks to go back in history')
    parser.add_argument('--months', type=int, help='Number of months to go back in history')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode with additional screenshots')
    
    args = parser.parse_args()
    
    try:
        asyncio.run(scrape_woolworths_history(
            days=args.days,
            weeks=args.weeks,
            months=args.months,
            debug=args.debug
        ))
        print("Shopping history successfully scraped")
    except Exception as e:
        print(f"Error: {e}")






























