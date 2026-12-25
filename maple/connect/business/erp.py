# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""ERP, inventory, commerce and fulfillment metadata.

Use canonical provider IDs. The final component identifies the returned record.
The route and scoped credential bind any enclosing project, company or store.
Use OAuth for ERPNext, a regional API host for commercetools, a store token
for Printful and existing REST access for Shopify and ShipStation V1.

https://api.akeneo.com/api-reference-paas-30.html
https://learn.microsoft.com/en-us/dynamics365/business-central/dev-itpro/api-reference/v2.0/api/dynamics_item_get
https://learn.microsoft.com/en-us/dynamics365/business-central/dev-itpro/webservices/api-endpoint-structure
https://docs.commercetools.com/api/projects/products
https://developer.ebay.com/api-docs/master/sell/inventory/openapi/3/sell_inventory_v1_oas3.json
https://docs.ecwid.com/api-reference/rest-api/products/get-product
https://docs.frappe.io/framework/user/en/api/rest
https://github.com/frappe/erpnext/blob/develop/erpnext/stock/doctype/item/item.json
https://developer.katanamrp.com/reference/getproduct
https://developer.katanamrp.com/reference/the-product-object
https://experienceleague.adobe.com/en/docs/commerce-learn/tutorials/getting-started/create-products/create-virtual-product
https://github.com/magento/magento2/blob/2.4-develop/app/code/Magento/Catalog/Model/Product/Attribute/Source/Status.php
https://developers.printful.com/docs/
https://developers.printify.com/
https://www.shipstation.com/docs/api/warehouses/get/
https://shopify.dev/docs/api/admin-rest/2026-07/resources/location
https://snipe-it.readme.io/reference/hardware-by-id
https://github.com/grokability/snipe-it/blob/master/app/Http/Transformers/AssetsTransformer.php
https://developers.squarespace.com/commerce-apis/v2/products
https://developers.swell.is/backend-api/products/retrieve-a-product
https://developers.swell.is/backend-api/authentication
https://developer.woocommerce.com/docs/apis/rest-api/v3/products
"""

from typing import Callable, Dict

from ..devops.profile import Data, Parts, Profile, field, require


def _flag(
    path: str, *, numeric: bool = False, key: str = "id", output: str = ""
) -> Callable[[Data, Parts], Data]:
    def project(data: Data, parts: Parts) -> Data:
        if numeric:
            number = field(data, key, int)
            require(number > 0 and str(number) == parts[-1])
        else:
            require(field(data, key, str) == parts[-1])
        return {output or path: field(data, path, bool)}

    return project


def _offer(data: Data, parts: Parts) -> Data:
    require(field(data, "offerId", str) == parts[0])
    status = field(data, "status", str)
    require(status in ("PUBLISHED", "UNPUBLISHED"))
    return {"status": status}


def _item(data: Data, parts: Parts) -> Data:
    require(field(data, "data.name", str) == parts[0])
    disabled = field(data, "data.disabled", int)
    require(disabled in (0, 1))
    return {"disabled": bool(disabled)}


def _magento(data: Data, parts: Parts) -> Data:
    require(field(data, "sku", str) == parts[0])
    status = field(data, "status", int)
    require(status in (1, 2))
    return {"enabled": status == 1}


def _printful(data: Data, parts: Parts) -> Data:
    require(field(data, "code", int) == 200)
    product = field(data, "result.sync_product", dict)
    require(str(field(product, "id", int)) == parts[0])
    return {"ignored": field(product, "is_ignored", bool)}


def _printify(data: Data, parts: Parts) -> Data:
    if "shop_id" in data:
        require(str(field(data, "shop_id", int)) == parts[0])
    require(field(data, "id", str) == parts[1])
    return {"visible": field(data, "visible", bool)}


def _squarespace(data: Data, parts: Parts) -> Data:
    products = field(data, "products", list)
    require(len(products) == 1 and type(products[0]) is dict)
    require(field(products[0], "id", str) == parts[0])
    return {"visible": field(products[0], "isVisible", bool)}


PROFILES: Dict[str, Profile] = {
    "akeneo": Profile(
        "Akeneo PIM product",
        "",
        ("identifier",),
        "/api/rest/v1/products/{0}",
        "bearer",
        _flag("enabled", key="identifier"),
    ),
    "businesscentral": Profile(
        "Dynamics 365 Business Central item",
        "api.businesscentral.dynamics.com",
        ("environment", "company_id", "item_id"),
        "/v2.0/{0}/api/v2.0/companies({1})/items({2})",
        "bearer",
        _flag("blocked"),
    ),
    "commercetools": Profile(
        "commercetools product",
        "",
        ("project_key", "product_id"),
        "/{0}/products/{1}",
        "bearer",
        _flag("masterData.published", output="published"),
    ),
    "ebay": Profile(
        "eBay inventory offer",
        "api.ebay.com",
        ("offer_id",),
        "/sell/inventory/v1/offer/{0}",
        "bearer",
        _offer,
    ),
    "ecwid": Profile(
        "Ecwid product",
        "app.ecwid.com",
        ("store_id", "product_id"),
        "/api/v3/{0}/products/{1}",
        "bearer",
        _flag("enabled", numeric=True),
    ),
    "erpnext": Profile(
        "ERPNext item", "", ("item_name",), "/api/resource/Item/{0}", "bearer", _item
    ),
    "katana": Profile(
        "Katana product",
        "api.katanamrp.com",
        ("product_id",),
        "/v1/products/{0}",
        "bearer",
        _flag("is_sellable", numeric=True, output="sellable"),
    ),
    "magento": Profile(
        "Magento default store product",
        "",
        ("sku",),
        "/rest/default/V1/products/{0}",
        "bearer",
        _magento,
    ),
    "printful": Profile(
        "Printful sync product",
        "api.printful.com",
        ("sync_product_id",),
        "/sync/products/{0}",
        "bearer",
        _printful,
    ),
    "printify": Profile(
        "Printify product",
        "api.printify.com",
        ("shop_id", "product_id"),
        "/v1/shops/{0}/products/{1}.json",
        "bearer",
        _printify,
    ),
    "shipstation": Profile(
        "ShipStation V1 warehouse",
        "ssapi.shipstation.com",
        ("warehouse_id",),
        "/warehouses/{0}",
        "basic",
        _flag("isDefault", numeric=True, key="warehouseId", output="default"),
    ),
    "shopify": Profile(
        "Shopify REST location",
        "",
        ("location_id",),
        "/admin/api/2026-07/locations/{0}.json",
        "header:X-Shopify-Access-Token",
        _flag("location.active", numeric=True, key="location.id", output="active"),
    ),
    "snipeit": Profile(
        "Snipe-IT asset",
        "",
        ("asset_id",),
        "/api/v1/hardware/{0}",
        "bearer",
        _flag("requestable", numeric=True),
    ),
    "squarespace": Profile(
        "Squarespace Commerce product",
        "api.squarespace.com",
        ("product_id",),
        "/v2/commerce/products/{0}",
        "bearer",
        _squarespace,
    ),
    "swell": Profile(
        "Swell product",
        "api.swell.store",
        ("product_id",),
        "/products/{0}",
        "basic",
        _flag("active"),
    ),
    "woocommerce": Profile(
        "WooCommerce product",
        "",
        ("product_id",),
        "/wp-json/wc/v3/products/{0}",
        "basic",
        _flag("featured", numeric=True),
    ),
}
