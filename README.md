# 🚀 Dewu Scraper

Dewu Scraper is a **free and open-source** scraper that gets you **unlimited** detailed Dewu data for free.

## ✨ What Can I Get?

- 👟 **Every size's own price, 25 sizes on a single Air Force 1** — style code, stock, delivery options, release date, images, specs, rating and 3D / AR models
- 🔍 **Search 330K+ Nike items and every other brand** — by name or style code, with 5 sorts, 15 colors and gender, brand, category and price filters
- 🔥 **Demand you can measure: 2.6M+ sold and 4.2M+ favorites on one sneaker** — sales and favorite counts, ratings, and every review with its photos and the size bought
- 🗂️ **Whole categories, up to 1,200 products per list** — sneakers, apparel, bags, shoes and accessories, each with its own filters

## 👟 Example: A Full Dewu Sneaker

```json
{
  "id": 60672682,
  "name": "Nike Air Force 1 Low '07 'Triple White'",
  "link": "https://www.poizon.com/product/60672682",
  "article_number": "CW2288-111",
  "brand": { "id": 144, "name": "Nike", "product_count_label": "330K items" },
  "category": { "id": 38, "name": "Sneakers", "link": "https://www.poizon.com/category/sneakers" },
  "price": { "amount": 108900, "currency": "KRW" },
  "release_date": "2021-02-15",
  "gender": "unisex",
  "size_system": "KR",
  "fit_advice": "Runs big, consider 0.5 size down.",
  "favorite_count": 4200000,
  "attributes": [{ "name": "Upper Material", "value": "Cow Leather" }, { "name": "Sole Material", "value": "Rubber" }],
  "variants": [
    {
      "id": 879447846,
      "name": "Nike Air Force 1 Low '07 'Triple White' White Original Shoe Box Included 240 (US 6)",
      "price": { "amount": 165810, "currency": "KRW" },
      "is_available": true,
      "badges": ["Lowest in 7 days"],
      "delivery_options": [{ "type": "International", "min_days": 9, "max_days": 12, "price": { "amount": 165810, "currency": "KRW" } }]
    }
  ],
  "reviews": { "average_rating": 5.0, "count": 22 },
  "media": { "has_3d": true, "has_ar": true },
  "authentication": { "title": "AUTHENTICATED BY EXPERTS & AI", "steps": 5 },
  "is_available": true
}
```

*Trimmed for readability.*

## 🚀 Unlimited Free Dewu Data — Get It in 60 Seconds

1️⃣ Clone and install:
```bash
git clone https://github.com/omkarcloud/dewu-scraper
cd dewu-scraper
python -m pip install -r requirements.txt
```

2️⃣ Set your proxy and start the API:
```bash
export DEWU_PROXY=http://user:pass@host:port
python run.py
```

Dewu Scraper needs a rotating datacenter proxy: Dewu gives one IP a captcha for 10 minutes after 70 to 119 searches or category lists in a row, so the scraper takes a fresh connection, and with it a fresh IP, every 50 of them.

3️⃣ Get your first data:
```bash
curl "http://localhost:8000/products/details?product=60672682"
```

```json
{
  "id": 60672682,
  "name": "Nike Air Force 1 Low '07 'Triple White'",
  "link": "https://www.poizon.com/product/60672682",
  "article_number": "CW2288-111",
  "brand": { "id": 144, "name": "Nike", "link": "https://www.poizon.com/brand/nike" },
  "category": { "id": 38, "name": "Sneakers", "link": "https://www.poizon.com/category/sneakers" },
  "price": { "amount": 108900, "currency": "KRW" },
  "release_date": "2021-02-15",
  "gender": "unisex",
  "size_system": "KR",
  "fit_advice": "Runs big, consider 0.5 size down.",
  "favorite_count": 4200000,
  "variants": [
    { "id": 879447846, "name": "Nike Air Force 1 Low '07 'Triple White' White Original Shoe Box Included 240 (US 6)", "price": { "amount": 165810, "currency": "KRW" }, "is_available": true }
  ],
  "reviews": { "average_rating": 5.0, "count": 22 },
  "is_available": true
}
```

All 4 endpoints are now live at `http://localhost:8000`.

## 📚 Endpoints

4 endpoints cover everything you need.

| Endpoint | Path | Returns |
|---|---|---|
| Product Details | `/products/details` | One product in full: every size's price, delivery, specs, 3D model |
| Search Products | `/products/search` | Products by name or style code, with 5 sorts and 7 filters |
| Product Reviews | `/products/reviews` | Ratings, texts, the size and color bought, and buyer photos |
| Category Products | `/categories/products` | Every product of a category, with the same sorts and filters |

Titles and labels come in English or Korean (`language`). Prices are in Korean won (KRW): the data comes from POIZON, Dewu's international store, and its Korean catalog. Review texts stay in Korean, as that store shows them.

## 🔍 Exploring Parameters

The same API is hosted on Omkar Cloud, and its playground is the easiest place to try parameters and see raw responses. Once a request looks right, run it locally for **unlimited free** data.

1. [Try the endpoints in the playground](https://www.omkar.cloud/tools/dewu-scraper/playground?utm_source=github&utm_medium=readme&utm_campaign=dewu-scraper&utm_content=exploring-parameters). Every parameter is pre-filled, so you see real data in one click. No sign-up needed.
2. [Sign up free](https://www.omkar.cloud/auth/sign-up?redirect=/tools/dewu-scraper/playground&utm_source=github&utm_medium=readme&utm_campaign=dewu-scraper&utm_content=exploring-parameters-sign-up) for 1,000 calls every month, no credit card.
3. Open the **Code** tab, copy the code, replace `https://dewu-scraper.omkar.cloud` with `http://localhost:8000` and drop the `API-Key` header. It now runs against your local API.

```python
import requests

# copied from the playground, host swapped for the local API
response = requests.get(
    "http://localhost:8000/products/details",
    params={"product": "60672682"},
)
print(response.json())
```

## 💬 Have Questions? We Have Answers.

You're a developer — we know how hard completing a project can be. So we offer full support: just message us and we'll reply ✅ with a solution within 1 working day.

[![Message Us on WhatsApp about Dewu Scraper](https://raw.githubusercontent.com/omkarcloud/assets/master/images/whatsapp-us.png)](https://www.omkar.cloud/l/dewu-scraper-github-whatsapp)

[![Ask Us by Email about Dewu Scraper](https://raw.githubusercontent.com/omkarcloud/assets/master/images/ask-on-email.png)](mailto:happy.to.help@omkar.cloud?subject=Help%20with%20Dewu%20Scraper%20API&body=I%20need%20help%20using%20the%20Dewu%20Scraper%20API.)

## ⚡ Popular Scrapers by Omkar Cloud

- [**Google Maps Scraper (3,100+ GitHub Stars)**](https://github.com/omkarcloud/google-maps-scraper) — type "dentists in New York", get every business as a ready-to-call lead list: phones, emails, websites & reviews. Up to 100K free leads/month.
- [**G2 Scraper**](https://www.omkar.cloud/tools/g2-scraper) — G2 product details, ratings & AI-found contacts
- [**Website Email Contact Scraper**](https://www.omkar.cloud/tools/website-email-contact-scraper) — emails, phones & socials from any website
- [**AliExpress Scraper**](https://www.omkar.cloud/tools/aliexpress-scraper-api) — live product details, SKU variants, stock & shipping
- [**Booking Scraper**](https://www.omkar.cloud/tools/booking-scraper) — Booking.com hotels: prices, ratings, rooms & amenities
- [**Etsy Scraper**](https://www.omkar.cloud/tools/etsy-scraper) — Etsy products: prices, discounts, shops & variations

## ⭐ Love It? [Star It ⭐!](https://github.com/omkarcloud/dewu-scraper)

Star the repo ⭐ and become my star hero!

It's just 1 click, but it means the world to me.

[![Star us on GitHub](https://raw.githubusercontent.com/omkarcloud/google-maps-scraper/master/screenshots/star-us.png)](https://github.com/omkarcloud/dewu-scraper)
