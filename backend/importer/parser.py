import csv
import io
import re
from datetime import datetime, date
from decimal import Decimal, InvalidOperation

# Canonical name mapping
NAME_ALIASES = {}


def normalize_name(raw_name):
    """Strip whitespace, title case, map known aliases."""
    if not raw_name or not raw_name.strip():
        return None
    name = raw_name.strip().title()
    return NAME_ALIASES.get(name, name)


def parse_amount(raw_amount):
    """Parse amount string: strip whitespace, remove commas, convert to Decimal."""
    if raw_amount is None:
        return None, []
    anomalies = []
    cleaned = str(raw_amount).strip()
    if not cleaned:
        return None, []

    if ',' in cleaned:
        anomalies.append((
            'format_comma_in_amount',
            f'Amount contains comma: "{cleaned}"',
            cleaned,
        ))
        cleaned = cleaned.replace(',', '')

    if cleaned != str(raw_amount).strip():
        if not any(a[0] == 'format_comma_in_amount' for a in anomalies):
            anomalies.append((
                'format_whitespace_in_amount',
                f'Amount has extra whitespace: "{raw_amount}"',
                raw_amount,
            ))

    try:
        amount = Decimal(cleaned)
        # Check for fractional paisa (more than 2 decimal places)
        if amount != amount.quantize(Decimal('0.01')):
            anomalies.append((
                'format_fractional_amount',
                f'Amount has fractional paisa: {amount}, rounded to '
                f'{amount.quantize(Decimal("0.01"))}',
                str(amount),
            ))
            amount = amount.quantize(Decimal('0.01'))
        return amount, anomalies
    except (InvalidOperation, ValueError):
        return None, [(
            'error_invalid_amount',
            f'Cannot parse amount: "{raw_amount}"',
            raw_amount,
        )]


def parse_date(raw_date):
    """Try multiple date formats. Return (date, format_used, anomalies)."""
    if not raw_date or not raw_date.strip():
        return None, None, []

    cleaned = raw_date.strip()
    anomalies = []

    # Try YYYY-MM-DD (standard)
    try:
        d = datetime.strptime(cleaned, '%Y-%m-%d').date()
        return d, 'standard', anomalies
    except ValueError:
        pass

    # Try DD/MM/YYYY
    try:
        d = datetime.strptime(cleaned, '%d/%m/%Y').date()
        parts = cleaned.split('/')
        day_val = int(parts[0])
        month_val = int(parts[1])
        if day_val <= 12 and month_val <= 12 and day_val != month_val:
            anomalies.append((
                'format_ambiguous_date',
                f'Date "{cleaned}" is ambiguous (DD/MM or MM/DD?). '
                f'Using DD/MM/YYYY \u2192 {d}',
                cleaned,
            ))
        elif day_val != month_val:
            anomalies.append((
                'format_date_nonstandard',
                f'Date "{cleaned}" parsed as DD/MM/YYYY \u2192 {d}',
                cleaned,
            ))
        return d, 'dd/mm/yyyy', anomalies
    except ValueError:
        pass

    # Try Mon DD (e.g., "Mar 14") - assume current year context (2026)
    try:
        d = datetime.strptime(cleaned + ' 2026', '%b %d %Y').date()
        anomalies.append((
            'format_date_incomplete',
            f'Date "{cleaned}" has no year. Assumed 2026 \u2192 {d}',
            cleaned,
        ))
        return d, 'short', anomalies
    except ValueError:
        pass

    return None, None, [(
        'error_invalid_date',
        f'Cannot parse date: "{cleaned}"',
        cleaned,
    )]


def parse_split_with(raw_split_with):
    """Parse semicolon-separated list of names."""
    if not raw_split_with or not raw_split_with.strip():
        return []
    return [normalize_name(n) for n in raw_split_with.split(';') if n.strip()]


def parse_split_details(raw_details, split_type):
    """Parse split details like 'Aisha 30%; Rohan 30%' or 'Aisha 1; Rohan 2'."""
    if not raw_details or not raw_details.strip():
        return {}

    result = {}
    parts = raw_details.split(';')
    for part in parts:
        part = part.strip()
        if not part:
            continue
        match = re.match(r'^(.+?)\s+([\d.]+)%?$', part)
        if match:
            name = normalize_name(match.group(1))
            value = Decimal(match.group(2))
            if name:
                result[name] = value

    return result


def parse_csv(file_content):
    """Parse entire CSV. Returns list of parsed row dicts and list of anomalies."""
    reader = csv.DictReader(io.StringIO(file_content))
    rows = []
    all_anomalies = []

    for i, raw_row in enumerate(reader, start=2):  # row 1 is header
        # Skip empty rows
        if all(not v or not v.strip() for v in raw_row.values()):
            all_anomalies.append({
                'row': i,
                'type': 'empty_row',
                'severity': 'info',
                'description': 'Empty row skipped',
                'original': '',
                'corrected': '',
                'action': 'skipped',
                'needs_approval': False,
            })
            continue

        row_anomalies = []

        # Parse date
        parsed_date, date_fmt, date_anomalies = parse_date(
            raw_row.get('date', '')
        )
        for atype, desc, orig in date_anomalies:
            row_anomalies.append({
                'type': atype,
                'severity': 'warning' if 'ambiguous' in atype else 'info',
                'description': desc,
                'original': orig,
                'corrected': str(parsed_date) if parsed_date else '',
                'action': (
                    'pending_approval' if 'ambiguous' in atype
                    else 'auto_corrected'
                ),
                'needs_approval': 'ambiguous' in atype,
            })

        # Parse amount
        parsed_amount, amount_anomalies = parse_amount(
            raw_row.get('amount', '')
        )
        for atype, desc, orig in amount_anomalies:
            sev = 'error' if 'error' in atype else 'info'
            row_anomalies.append({
                'type': atype,
                'severity': sev,
                'description': desc,
                'original': orig,
                'corrected': str(parsed_amount) if parsed_amount else '',
                'action': 'auto_corrected' if parsed_amount else 'skipped',
                'needs_approval': False,
            })

        # Parse payer
        raw_payer = raw_row.get('paid_by', '')
        parsed_payer = normalize_name(raw_payer)
        if (
            raw_payer
            and raw_payer.strip()
            and parsed_payer
            and parsed_payer != raw_payer.strip()
        ):
            row_anomalies.append({
                'type': 'format_name_normalized',
                'severity': 'info',
                'description': (
                    f'Name "{raw_payer.strip()}" normalized to "{parsed_payer}"'
                ),
                'original': raw_payer.strip(),
                'corrected': parsed_payer,
                'action': 'auto_corrected',
                'needs_approval': False,
            })
        if not parsed_payer:
            row_anomalies.append({
                'type': 'missing_payer',
                'severity': 'error',
                'description': (
                    f'No payer specified for '
                    f'"{raw_row.get("description", "")}"'
                ),
                'original': '',
                'corrected': '',
                'action': 'pending_approval',
                'needs_approval': True,
            })

        # Parse currency
        raw_currency = raw_row.get('currency', '').strip()
        if not raw_currency:
            raw_currency = 'INR'
            row_anomalies.append({
                'type': 'missing_currency',
                'severity': 'warning',
                'description': 'No currency specified. Defaulting to INR.',
                'original': '',
                'corrected': 'INR',
                'action': 'auto_corrected',
                'needs_approval': True,
            })

        # Parse split participants
        split_with = parse_split_with(raw_row.get('split_with', ''))

        # Parse split details
        split_type = raw_row.get('split_type', '').strip().lower()
        split_details = parse_split_details(
            raw_row.get('split_details', ''), split_type
        )

        row_data = {
            'row_number': i,
            'date': parsed_date,
            'description': raw_row.get('description', '').strip(),
            'paid_by': parsed_payer,
            'amount': parsed_amount,
            'currency': raw_currency.upper(),
            'split_type': split_type,
            'split_with': split_with,
            'split_details': split_details,
            'notes': raw_row.get('notes', '').strip(),
            'raw_row': raw_row,
        }

        # Attach anomalies to row
        for a in row_anomalies:
            a['row'] = i
        all_anomalies.extend(row_anomalies)
        rows.append(row_data)

    return rows, all_anomalies
