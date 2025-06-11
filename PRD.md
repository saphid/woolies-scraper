I want to make a playwright python script that gets all my past shopping history from Woolies.
I need to extract current login cookies etc from my zen browser (firefox based) and use them in the playwright script.
It needs to go to https://www.woolworths.com.au/shop/mylists Then click on the "View shops" link with a selector that has these details
<a aria-labelledby="past_shops_title" > View shops </a>

WHen the next page loads which you can tell cause there will be an an item with contents with class "product-list-item-title"

Then I want you to get each item in the list idenitified by class=" product-list"

each item has class "product-list--tile"
in each item there is a <a> tag with a class "product-list-item-title" that has the name of the item
and a <span> tag with a class "price-per-cup" that has the price of the item
each item has a price class= product-tile-price
each item has a url in the href attribute of the <a> tag with a class "product-list-item-title"
and each item has an image in the src attribute of the <img> tag with a class "product-list-item-image"
The date of the shop is in the <h2> tag with a class "product-list-item-date"

There is a set of list items for each past shops. you can tell the date of the shop by the <span> tag with a class="nav-list-item-title">  9th   June   2025 </span>

You can validate that after clicking the past shop for the next date that the page has loaded by tell cause there will be an an item with contents with class "product-list-item-title"

I want you to make a json file that contains all the data for each item in each list for each past shop. 