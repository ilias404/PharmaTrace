{
    "name": "PharmaTrace Logistics",
    "summary": "Pharmaceutical logistics monitoring for Oriental Pharma Distribution",
    "version": "19.0.1.0.0",
    "category": "Inventory/Inventory",
    "license": "LGPL-3",
    "author": "PharmaTrace Project",
    "website": "https://example.invalid/pharmatrace",
    "depends": ["stock", "purchase", "sale_management", "mail", "product_expiry"],
    "data": [
        "security/ir.model.access.csv",
        "security/temperature_record_rule.xml",
        "security/kpi_record_rule.xml",
        "data/logistics_cron.xml",
        "views/pharmatrace_alert_views.xml",
        "views/logistics_kpi_views.xml",
        "views/cold_chain_views.xml",
        "views/pharmatrace_menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "pharmatrace/static/src/scss/dashboard.scss",
        ],
    },
    "application": True,
    "installable": True,
}
