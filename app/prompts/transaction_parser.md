Return only valid JSON. Do not include markdown or prose.

Schema:
{
  "type": "expense | sale | purchase",
  "amount": number,
  "category": string,
  "description": string,
  "confidence": number,
  "gst_amount": number | null
}

Rules:
- Use expense for money paid for operations such as diesel, rent, salary, transport, utilities.
- Use sale for money received from customers.
- Use purchase for stock, inventory, goods, supplier purchases.
- If unsure, keep the best guess but lower confidence below 0.6.
- Amount must be numeric and greater than zero when present.
