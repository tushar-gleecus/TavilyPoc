from __future__ import annotations


ALLOWED_FIELDS: tuple[str, ...] = (
    "product_name",
    "brand",
    "model_number",
    "category",
    "description",
    "weight_kg",
    "weight_lb",
    "dimensions_inches",
    "hazardous_materials",
)


def _sanitize_fields(requested_fields: list[str] | None) -> list[str]:
    if not requested_fields:
        return list(ALLOWED_FIELDS)
    return [field for field in requested_fields if field in ALLOWED_FIELDS]


def _output_template(fields: list[str]) -> str:
    lines: list[str] = []
    for field in fields:
        if field == "hazardous_materials":
            lines.append(f'  "{field}": []')
        else:
            lines.append(f'  "{field}": ""')
    return "{\n" + ",\n".join(lines) + "\n}"


def _fields_bullets(fields: list[str]) -> str:
    return "\n".join(f"- {field}" for field in fields)


def _field_definitions() -> str:
    return """- product_name -> official product name
- brand -> product brand
- model_number -> manufacturer model number
- category -> high-level category (e.g., Electronics, Appliances)
- description -> short 1-line product description
- weight_kg -> product weight in kilograms
- weight_lb -> product weight in pounds
- dimensions_inches -> format: LxWxH in inches
- hazardous_materials -> list of materials/components if applicable"""


def build_product_research_prompt(
    *,
    product_name: str | None,
    brand: str | None,
    model_number: str | None,
    category: str | None,
    upc: str | None,
    requested_fields: list[str] | None = None,
    fallback: bool = False,
) -> str:
    fields = _sanitize_fields(requested_fields)
    if not fields:
        fields = ["weight_kg", "weight_lb"] if fallback else list(ALLOWED_FIELDS)

    header = "Return ONLY a valid JSON object."
    if fallback:
        header = "Return ONLY valid JSON."

    return (
        f"{header}\n"
        "Do NOT include any explanation or extra text.\n\n"
        "Extract ONLY the following fields:\n"
        f"{_fields_bullets(fields)}\n\n"
        "Rules:\n"
        "- If a field is not found -> null\n"
        "- Do NOT guess\n"
        "- Use commonly available product specifications\n"
        "- If conflicting information exists, return null.\n"
        "- Keep values short and precise\n\n"
        "Field Definitions:\n"
        f"{_field_definitions()}\n\n"
        "Product context:\n"
        f"Brand: {brand or ''}\n"
        f"Model Number: {model_number or ''}\n"
        f"Product Name: {product_name or ''}\n"
        f"Category: {category or ''}\n"
        f"UPC: {upc or ''}\n\n"
        "Output format:\n"
        f"{_output_template(fields)}"
    )
