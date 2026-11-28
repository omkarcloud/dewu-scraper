"""Raw Poizon JSON -> clean dicts for /dewu/*. Pure functions, no I/O.

Fixtures were captured from the signed-out Korean storefront on 2026-11-27:
search_nike/page_2/past_end/price_filter/price_asc/style_code.json,
category_sneakers/past_end.json, product_shoes/jewelry/not_found.json and
reviews_page_1/page_2/empty.json. Internal user, inventory and tracking ids
are deliberately excluded; source/global SPU ids are retained as product
mapping data approved at the research checkpoint.
"""
import re
from datetime import datetime, timedelta, timezone

from dewu import refs
from scraper_utils.dates import iso_date, iso_day
from scraper_utils.text import clean, html_to_text, multiline, text_list
from scraper_utils.values import amount, as_dict, as_list, count, g, rating, scaled_number_korean, to_int


def _text(value):
    value = clean(value)
    return None if value and value.lower() == "null" else value


def _plain(value):
    """Public text without HTML or the storefront's icon/template markers."""
    if not isinstance(value, str):
        return None
    value = value.replace("$(freightInfo)", " ").replace("{logo}", " ")
    value = re.sub(r"icon_[A-Za-z0-9_]+", " ", value)
    return html_to_text(value)


def _money(node):
    node = as_dict(node)
    money = as_dict(node.get("money"))
    return {
        "amount": amount(money.get("amount") if money.get("amount") is not None else money.get("minUnitVal")),
        "currency": _text(money.get("currency")) or _text(node.get("symbol")),
    }


def _epoch_day(value):
    # the site's "no date" is 1970-01-01 in China time (-28800000, sellDate "1970.01.01"), never a release
    milliseconds = to_int(value)
    if not milliseconds or milliseconds <= 0:
        return None
    try:
        return datetime.fromtimestamp(milliseconds / 1000, timezone(timedelta(hours=8))).date().isoformat()
    except (OverflowError, OSError, ValueError):
        return None


def _image(node):
    node = as_dict(node)
    return {
        "link": refs.absolute_link(node.get("url") or node.get("imageUrl")),
        "width": to_int(node.get("width")),
        "height": to_int(node.get("height")),
        "color_style": _text(node.get("colorStyle")),
        "is_model_wear": node.get("modelWear") if isinstance(node.get("modelWear"), bool) else None,
    }


def _attributes(rows, key="key", value="value"):
    return [{"name": _text(row.get(key)), "value": _text(row.get(value))}
            for row in as_list(rows) if isinstance(row, dict) and _text(row.get(key))]


def _style_code(data):
    """The base property the site marks ARTICLE_NUMBER ("Style ID"): the
    only style code of a product without a 3D or AR model (jewelry)."""
    for row in as_list(data.get("baseProperties")):
        if isinstance(row, dict) and row.get("itemType") == "ARTICLE_NUMBER" and _text(row.get("value")):
            return _text(row.get("value"))
    return None


def parse_product_row(row):
    """One search/category product row."""
    row = as_dict(row)
    product_id = to_int(row.get("spuId"))
    return {
        "id": product_id,
        "name": _text(row.get("title")),
        "link": refs.absolute_link(row.get("url")),
        "article_number": _text(row.get("articleNumber")),
        "brand": {"id": to_int(row.get("brandId")), "name": _text(row.get("brandName"))},
        "category": {
            "id": to_int(row.get("categoryId")),
            "name": _text(row.get("categoryName")),
            "level_1_id": to_int(row.get("level1CategoryId")),
            "level_1_name": _text(row.get("level1CategoryName")),
            "level_2_id": to_int(row.get("level2CategoryId")),
            "level_2_name": _text(row.get("level2CategoryName")),
            "google_product_category": _text(row.get("googleProductCategory")),
        },
        "image": refs.absolute_link(row.get("logoUrl")),
        "price": _money(row.get("minSpuPrice")),
        "sales_label": _text(row.get("saleTag")),
        "sales_count": scaled_number_korean(row.get("saleTag")),
        "default_variant_id": to_int(row.get("skuId")),
        "release_date": _epoch_day(row.get("sellDate")),
        "region": _text(row.get("region")),
        "language": _text(row.get("language")),
        "status": to_int(row.get("status")),
        "label": _text(g(row, "labelModel", "labelName")),
    }


def _facet_items(facet):
    return [{
        "value": _text(item.get("value")),
        "label": _text(item.get("name")),
        "count": count(item.get("count")),
        "color_hex": _text(item.get("label")),
        "image": refs.absolute_link(item.get("labelUrl")),
    } for item in as_list(facet.get("items")) if isinstance(item, dict)]


def parse_facets(facets):
    """Facet tree -> a flat list, retaining group labels and nested facets."""
    out = []
    for facet in as_list(facets):
        if not isinstance(facet, dict):
            continue
        children = [parse_facets([child])[0] for child in as_list(facet.get("nestedFacets"))
                    if isinstance(child, dict)]
        out.append({
            "key": _text(facet.get("key")),
            "name": _text(facet.get("name")),
            "module": _text(facet.get("module")),
            "type": to_int(facet.get("type")),
            "values": _facet_items(facet),
            "children": children,
        })
    return out


def _unique_facets(facets):
    """A listing answer carries its facets twice (`facetPanel`, then
    `facetList`, a subset of it): the first copy of each key and module."""
    seen, out = set(), []
    for facet in facets:
        marker = (facet["key"], facet["module"])
        if marker not in seen:
            seen.add(marker)
            out.append(facet)
    return out


def parse_sorts(data):
    """The site's sort tokens and labels, including both price directions."""
    out = []
    for tab in as_list(g(data, "sortTabInfo", "tabSortMappings")):
        for mode in as_list(tab.get("sortModes")):
            out.append({
                "sort_type": to_int(tab.get("sortType")),
                "sort_mode": to_int(mode.get("sortMode")),
                "label": _text(mode.get("tabText")) or _text(tab.get("tabText")),
            })
    return out


def _pagination(data, page, limit):
    total = count(data.get("total"))
    return {
        "page": page,
        "items_per_page": limit,
        "total_pages": -(-total // limit) if total else 0,
        "total_count": total,
    }


def parse_search(payload, page, limit):
    data = as_dict(as_dict(payload).get("data"))
    rows = as_list(data.get("spuList"))
    return {
        "results": [parse_product_row(row) for row in rows],
        "facets": _unique_facets(parse_facets(as_list(data.get("facetPanel")) + as_list(data.get("facetList")))),
        "available_sorts": parse_sorts(data),
        "aggregate_total": count(data.get("aggTotal")),
        "pagination": _pagination(data, page, limit),
    }


def parse_category_by_id(payload, category_id, page, limit):
    """A category listed by its id (the list call, scene 2), with the keys of
    parse_category. That call names no category, so only its id is known."""
    data = as_dict(as_dict(payload).get("data"))
    return {
        "category": {"id": category_id, "name": None, "link": None, "title": None, "description": None},
        "results": [parse_product_row(row) for row in as_list(data.get("spuList"))],
        "facets": _unique_facets(parse_facets(as_list(data.get("facetPanel")) + as_list(data.get("facetList")))),
        "available_sorts": parse_sorts(data),
        "aggregate_total": count(data.get("aggTotal")),
        "pagination": _pagination(data, page, limit),
    }


def parse_category(payload, page, limit):
    data = as_dict(as_dict(payload).get("data"))
    search = as_dict(data.get("searchFromV1Resp"))
    breadcrumbs = as_dict(data.get("appBreadcrumbsResp"))
    level_1 = as_dict(breadcrumbs.get("frontLevel1CategoryInfo"))
    level_2 = as_dict(breadcrumbs.get("frontLevel2CategoryInfo"))
    link_info = as_dict(data.get("linkUrlInfo"))
    category = {
        "id": to_int(data.get("categoryId")) or to_int(level_1.get("id")) or to_int(level_2.get("id")),
        "name": _text(level_2.get("name")) or _text(level_1.get("name")),
        "link": refs.absolute_link(g(link_info, "canonicalUrl") or g(link_info, "url") or level_1.get("url")),
        "title": _text(data.get("categoryTitleFromUrl")),
        "description": _text(level_2.get("seoH1Title")) or _text(level_1.get("seoH1Title")),
    }
    return {
        "category": category,
        "results": [parse_product_row(row) for row in as_list(search.get("spuList"))],
        "facets": _unique_facets(parse_facets(as_list(data.get("globalFacets")) + as_list(search.get("facetPanel"))
                                              + as_list(search.get("facetList")))),
        "available_sorts": parse_sorts(search),
        "aggregate_total": count(search.get("aggTotal")),
        "pagination": _pagination(search, page, limit),
    }


def _variant_properties(sku, sale_properties):
    names = {}
    for prop in as_list(sale_properties):
        level = to_int(prop.get("level"))
        for group in as_list(prop.get("propertyList")):
            for item in as_list(g(group, "propertyItemModels")):
                names[(level, to_int(item.get("propertyValueId")))] = {
                    "name": _text(prop.get("name")),
                    "value": _text(item.get("value")),
                    "image": refs.absolute_link(item.get("url")),
                }
    return [names[(to_int(ref.get("level")), to_int(ref.get("propertyValueId")))]
            for ref in as_list(sku.get("properties"))
            if (to_int(ref.get("level")), to_int(ref.get("propertyValueId"))) in names]


def _delivery_options(sku):
    out = []
    for option in as_list(sku.get("skuSpeedInfo")):
        if not isinstance(option, dict):
            continue
        out.append({
            "type": _text(option.get("tradeLabel")) or _text(g(option, "labelInfo", "name")),
            "min_days": to_int(option.get("minDay")),
            "max_days": to_int(option.get("maxDay")),
            "estimate": _text(option.get("speedInfoTip")),
            "description": _plain(option.get("skuDeliveryDesc")),
            "price": _money(option.get("speedPrice")),
        })
    return out


def _parse_sku(sku, sale_properties):
    price = _money(sku.get("minPrice"))
    return {
        "id": to_int(sku.get("skuId")),
        "source_id": to_int(sku.get("sourceSkuId")),
        "name": _text(sku.get("skuTitle")),
        "properties": _variant_properties(sku, sale_properties),
        "price": price,
        "authentication_price": amount(sku.get("authPrice")),
        "is_available": bool(price["amount"] is not None) and to_int(sku.get("status")) == 1,
        "status": to_int(sku.get("status")),
        "badges": text_list([g(tag, "name") for tag in as_list(sku.get("bizTagList"))]),
        "coupon": _plain(g(sku, "couponInfo", "content")),
        "delivery_options": _delivery_options(sku),
    }


def _review_summary(data):
    reviews = as_dict(data.get("commodityReviews"))
    return {
        "average_rating": rating(reviews.get("spuAvgScore") or reviews.get("spuAvgScoreNumber")),
        "count": count(reviews.get("reviewsCount")),
        "tags": [{"id": to_int(tag.get("tagId")), "name": _text(tag.get("tagName")),
                  "count": count(tag.get("count"))} for tag in as_list(reviews.get("contentTagList"))],
        "size_feedback": [{"name": _text(row.get("name")), "value": _text(row.get("rateText"))}
                          for row in as_list(reviews.get("sizeFeelingModule"))],
        "featured_reviews": [_review(row) for row in as_list(reviews.get("reviewsDetailList"))],
        "community_posts": [{
            "id": _text(post.get("contentId")),
            "published_at": iso_date(post.get("publishDate")),
            "author": {"name": _text(post.get("userName")), "avatar": refs.absolute_link(post.get("userIcon"))},
            "text": multiline(post.get("contentData")) if not isinstance(post.get("contentData"), list)
                    else "\n".join(text_list(post.get("contentData"))) or None,
            "images": [_image(image) for image in as_list(post.get("images"))],
            "like_count": count(post.get("likeCount")),
        } for post in as_list(reviews.get("goodsContents"))],
    }


def _media(data):
    model_3d = as_dict(g(data, "commodity3DModel", "model3dInfo"))
    model_ar = as_dict(g(data, "commodityArModel", "modelArInfo"))
    video = as_dict(data.get("videoInfo"))
    return {
        "has_3d": bool(g(data, "commodity3DModel", "exist3dInfo")),
        "model_3d": {
            "link": refs.absolute_link(model_3d.get("url")),
            "cover_image": refs.absolute_link(model_3d.get("coverUrl")),
            "animated_image": refs.absolute_link(model_3d.get("gifUrl")),
            "article_number": _text(model_3d.get("articleNum")),
        } if model_3d else None,
        "has_ar": bool(g(data, "commodityArModel", "existArInfo")),
        "model_ar": {
            "ios_link": refs.absolute_link(model_ar.get("urlBd")),
            "android_link": refs.absolute_link(model_ar.get("urlBdAndroid")),
            "article_number": _text(model_ar.get("articleNum")),
        } if model_ar else None,
        "video": {
            "link": refs.absolute_link(video.get("videoUrl")),
            "h264_link": refs.absolute_link(video.get("h264Url")),
            "cover_image": refs.absolute_link(video.get("coverImgUrl")),
            "width": to_int(video.get("videoWidth")),
            "height": to_int(video.get("videoHeight")),
        } if video else None,
    }


def parse_product(payload):
    """Full product details, variants, media, services and review summary."""
    data = as_dict(as_dict(payload).get("data"))
    buy = as_dict(data.get("buyDialogModel"))
    detail = as_dict(buy.get("detail"))
    product_id = to_int(detail.get("spuId"))
    brand_model = as_dict(data.get("brandItemsModel"))
    sale_properties = as_list(buy.get("saleProperties"))
    properties = _attributes(data.get("baseProperties"))
    property_groups = []
    for block in as_list(g(data, "propertyModule", "propertyBlocks")):
        rows = _attributes(g(block, "propertyList"), key="name", value="value")
        properties.extend(rows)
        property_groups.append({"name": _text(block.get("title")), "type": _text(block.get("type")),
                                "is_show_title": bool(block.get("isShowTitle")), "attributes": rows})
    seen = set()
    unique_properties = []
    for prop in properties:
        marker = (prop["name"], prop["value"])
        if marker not in seen:
            seen.add(marker)
            unique_properties.append(prop)
    descriptions = [_plain(row.get("content")) for row in as_list(g(data, "detailTextModule", "detailTextList"))]
    descriptions += [_plain(row.get("content")) for row in as_list(data.get("imageAndText"))]
    return {
        "id": product_id,
        "source_id": to_int(detail.get("sourceSpuId")),
        "global_id": to_int(detail.get("globalSpuId")),
        "name": _text(detail.get("title")),
        "link": refs.SITE + "/product/" + str(product_id) if product_id else None,
        "article_number": _text(g(data, "commodity3DModel", "model3dInfo", "articleNum"))
                          or _text(g(data, "commodityArModel", "modelArInfo", "articleNum"))
                          or _style_code(data),
        "brand": {
            "id": to_int(detail.get("brandId")) or to_int(brand_model.get("brandId")),
            "name": _text(detail.get("brandName")) or _text(brand_model.get("brandName")),
            "link": refs.absolute_link(detail.get("brandUrl")),
            "logo": refs.absolute_link(brand_model.get("brandLogo")),
            "product_count_label": _text(brand_model.get("brandItems")),
        },
        "category": {
            "id": to_int(detail.get("categoryId")),
            "name": _text(detail.get("frontCategoryName")),
            "link": refs.absolute_link(detail.get("frontCategoryUrl")),
            "level_1_id": to_int(detail.get("level1CategoryId")),
            "level_2_id": to_int(detail.get("level2CategoryId")),
            "google_product_category": _text(detail.get("googleProductCategory")),
        },
        "image": refs.absolute_link(detail.get("logoUrl")),
        "images": [_image(image) for image in as_list(data.get("imageModels"))],
        "detail_images": [_image(image) for image in as_list(data.get("detailImageList"))],
        "price": _money(data.get("price")),
        "release_date": _epoch_day(detail.get("sellDateTimestamp")),
        "release_month": None if (_text(detail.get("sellDate")) or "").startswith("1970") else _text(detail.get("sellDate")),
        "region": _text(detail.get("areaName")),
        "language": _text(detail.get("language")),
        "gender": _text(detail.get("gender")),
        "age_range": _text(detail.get("ageRange")),
        "size_system": _text(detail.get("sizeSystem")),
        "fit_advice": _text(g(buy, "offSizeInfo", "deviationSizeTips")),
        "series_ids": [to_int(value) for value in as_list(detail.get("seriesIds"))],
        "attributes": unique_properties,
        "attribute_groups": property_groups,
        "description": "\n".join(text_list(descriptions)) or None,
        "description_sections": [{"title": _text(row.get("subTitle")), "text": _plain(row.get("content"))}
                                 for row in as_list(g(data, "detailTextModule", "detailTextList"))],
        "variants": [_parse_sku(sku, sale_properties) for sku in as_list(buy.get("skus"))],
        "default_variant_id": to_int(g(buy, "defaultSelectSku", "skuId")),
        "favorite_count": scaled_number_korean(data.get("favoriteNum")),
        "favorite_count_label": _text(data.get("favoriteNum")),
        "reviews": _review_summary(data),
        "media": _media(data),
        "authentication": {
            "title": _text(g(data, "authenticatedInfo", "title")),
            "description": _text(g(data, "authenticatedInfo", "content")),
            "steps": to_int(g(data, "authenticatedInfo", "stepNum")),
        },
        "delivery": {
            "description": _plain(g(data, "deliveryInfo", "content")),
            "estimate": _plain(buy.get("estimateDefaultDesc")),
            "returns": _plain(g(data, "returnAndBack", "content")),
            "easy_return": _text(g(data, "easyReturnInfo", "content")),
            "easy_return_points": text_list(g(data, "easyReturnInfo", "contents")),
            "return_policy_link": refs.absolute_link(g(data, "easyReturnInfo", "jumpUrl")),
            "is_shipping_protection_available": bool(g(data, "shipProtectionInfo", "support")),
        },
        # sizeImageList holds groups ({"title": "DIMENSIONS & CAPACITY", "images": [{url, width, height}]}, 65693982)
        "size_guide_images": [_image(image) for group in as_list(data.get("sizeImageList"))
                              for image in (as_list(as_dict(group).get("images")) or [group])],
        "payment_methods": text_list(data.get("paymentMethods")),
        "support": _text(g(data, "shoppingAtEase", "content")),
        "status": to_int(detail.get("status")),
        "is_available": to_int(detail.get("buyStatus")) == 1 if detail.get("buyStatus") is not None else None,
    }


def _review(row):
    row = as_dict(row)
    body = row.get("reviewData")
    if isinstance(body, list):
        body = "\n".join(text_list(body))
    return {
        "id": _text(row.get("contentId") or row.get("reviewId")),
        "text": multiline(body),
        "rating": rating(row.get("score")),
        "published_at": iso_day((row.get("publishDate") or "").replace("/", "-")) or iso_date(row.get("publishDate")),
        "author": {"name": _text(row.get("userName")), "avatar": refs.absolute_link(row.get("userIcon"))},
        "variant": _text(row.get("skuProperty")),
        "attributes": _attributes(row.get("productParamList"), key="frontLocalName", value="frontLocalValue")
                      + _attributes(row.get("bodyParamList"), key="questionName", value="optionContent"),
        "images": [_image(image) for image in as_list(row.get("images"))],
        "tags": text_list([g(tag, "tagName") for tag in as_list(row.get("tagList"))]),
        "like_count": count(row.get("likeCount")),
        "is_translated": bool(row.get("fromOtherLang")),
        "seller_reply": multiline(row.get("poizonReply")),
    }


def parse_reviews(payload, page, limit):
    data = as_dict(as_dict(payload).get("data"))
    extra = as_dict(data.get("extra"))
    total = count(data.get("total"))
    return {
        "summary": {
            "average_rating": rating(extra.get("score") or extra.get("scoreNumber")),
            "count": total,
            "size_feedback": [{"name": _text(row.get("name")), "value": _text(row.get("rateText"))}
                              for row in as_list(extra.get("sizeFeelingModule"))],
        },
        "reviews": [_review(row) for row in as_list(data.get("contents")) + as_list(data.get("otherReviewsItems"))],
        "pagination": {
            "page": page,
            "items_per_page": limit,
            "total_pages": to_int(data.get("pages")) or 0,
            "total_count": total,
        },
    }
