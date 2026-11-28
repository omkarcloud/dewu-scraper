"""Use the scraper straight from Python, no server needed.

    python main.py

Each call validates its params with the same schema the API uses (so the
defaults apply) and returns the same JSON the API does, except that a list
keeps its `pagination` block instead of next / previous links. The results
are written to output/*.json.
"""
import json
import os

from dewu import api, schemas
from schema_fields import load_query

os.makedirs("output", exist_ok=True)


def run(schema_cls, impl, **params):
    data, error = load_query(schema_cls, {k: str(v) for k, v in params.items()})
    if error:
        raise ValueError(error)
    return impl(**data)


def save(name, data):
    path = os.path.join("output", name)
    with open(path, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"saved {path}")


if __name__ == "__main__":
    # Nike Air Force 1 Low '07 'Triple White': style code, every size's price, stock and
    # delivery options, images, attributes, rating and its 3D and AR models
    save("products_details.json", run(schemas.ProductsDetailsSchema, api.products_details, product='60672682'))

    # a search for "nike": 60 products a page with style code, price, sales count, brand,
    # category and image, plus the filters the site offers for it
    save("products_search.json", run(schemas.ProductsSearchSchema, api.products_search, query='nike'))

    # the Air Force 1's reviews: rating, text, date, the size and color bought and photos,
    # 20 a page (review text is Korean, as the Korean store shows it)
    save("products_reviews.json", run(schemas.ProductsReviewsSchema, api.products_reviews, product='60672682'))
