"""Generate complete source trees for six independent batch-processing packages."""
from string import Template


INGEST = '''"""Convert partner batches and the internal compact row format."""

from .schema import COLUMNS, validate_rows


def read_partner(records):
    """Legacy dict input is deliberately strict. Additional columns are ignored."""
    converted = []
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise TypeError(f"record {index} should be a mapping")
        missing = set(COLUMNS).difference(record)
        if missing:
            raise ValueError(f"missing fields on row {index}: {sorted(missing)}")
        converted.append([record[column] for column in COLUMNS])
    validate_rows(converted)
    return converted


def split_uploads(records, page_size):
    """Preserve delivery boundaries for partner acknowledgements."""
    if page_size < 1:
        raise ValueError("page size must be positive")
    for i in range(0, len(records), page_size):
        yield read_partner(records[i:i+page_size])


def preview_values(rows):
    """The dashboard preview displays one raw value per row, in arrival order."""
    validate_rows(rows)
    return [row[-1] for row in rows]


$first

def collect_pages(pages):
    """Apply production normalization only after assembling every page."""
    rows = []
    for page in pages:
        validate_rows(page)
        rows.extend(page)
    return $first_name(rows)


def audit_upload(records):
    accepted = []
    rejected = []
    for index, record in enumerate(records):
        try:
            accepted.extend(read_partner([record]))
        except (TypeError, ValueError) as exc:
            rejected.append((index, str(exc)))
    return {"rows": accepted, "errors": rejected}
'''

POLICY = '''"""Integer policy calculations for $title."""

from .schema import validate_setting


def estimate_total(values, factor):
    """Legacy preview only. Some sites display the raw total alongside this."""
    if factor < 0:
        raise ValueError("negative factor")
    return sum(values) * factor


def preview_bands(values, boundaries):
    """Report how many values would fall under each hypothetical threshold."""
    bands = []
    for point in sorted(set(boundaries)):
        lower = [v for v in values if v <= point]
        bands.append({
            "through": point,
            "count": len(lower),
            "total": sum(lower),
        })
    return bands


def reconcile_legacy(value, expected, tolerance=0):
    if tolerance < 0:
        raise ValueError("invalid tolerance")
    delta = value - expected
    return {"balanced": abs(delta) <= tolerance, "difference": delta}


$second

def quote_options(values, candidates):
    """Compare possible settings without persisting them."""
    output = {}
    for candidate in candidates:
        validate_setting(candidate)
        if candidate in output:
            continue
        quoted = $second_name(values, candidate)
        output[candidate] = {"value": quoted, "items": len(values)}
    return output


def compare_options(values, old, new):
    estimates = quote_options(values, [old, new])
    before = estimates[old]["value"]
    after = estimates[new]["value"]
    return {
        "previous": before,
        "proposed": after,
        "change": after - before,
        "increased": after > before,
    }


def summarize_changes(groups, old, new):
    totals = {"increase": 0, "decrease": 0, "unchanged": 0}
    for group in groups:
        change = compare_options(group, old, new)["change"]
        bucket = "increase" if change > 0 else "decrease" if change < 0 else "unchanged"
        totals[bucket] += 1
    return totals
'''

SERVICE = '''"""Batch API shared by the interactive dashboard and scheduled deliveries."""

from .ingest import $first_name, collect_pages, read_partner, preview_values
from .policy import $second_name, compare_options, estimate_total
from .schema import validate_setting, validate_rows


def process(rows, $parameter):
    return $second_name($first_name(rows), $parameter)


def quote(batch):
    rows = batch["rows"]
    setting = batch["$parameter"]
    validate_rows(rows)
    validate_setting(setting)
    return {"id": batch["id"], "value": process(rows, setting), "items": len(rows)}


def partner_quote(batch_id, records, setting):
    return quote({"rows": read_partner(records), "id": batch_id, "$parameter": setting})


def finish_upload(batch_id, pages, setting):
    validate_setting(setting)
    values = collect_pages(pages)
    return {
        "id": batch_id,
        "value": $second_name(values, setting),
        "normalized": len(values),
    }


def reprice(batch, new_setting):
    validate_rows(batch["rows"])
    values = $first_name(batch["rows"])
    return compare_options(values, batch["$parameter"], new_setting)


def dashboard_preview(rows, factor):
    raw = preview_values(rows)
    return {"count": len(raw), "values": raw, "estimate": estimate_total(raw, factor)}


def quote_many(batches):
    """Preserve client ordering. Report validation errors per client batch."""
    for batch in batches:
        try:
            yield {"ok": True, "result": quote(batch)}
        except (KeyError, TypeError, ValueError) as error:
            yield {"ok": False, "error": str(error)}
'''

SCHEMA = '''"""Public input schema. Internal processing receives validated integers."""

COLUMNS = $fields
POLICY_KEY = "$parameter"
MINIMUM = $low
MAXIMUM = $high


def validate_setting(value):
    if type(value) is not int:
        raise TypeError(f"{POLICY_KEY} must be an integer")
    if value < MINIMUM or (MAXIMUM is not None and value > MAXIMUM):
        raise ValueError(f"{POLICY_KEY} outside supported range")


def validate_rows(rows):
    if not isinstance(rows, list):
        raise TypeError("expected a JSON array")
    for index, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(COLUMNS):
            raise ValueError(f"wrong width on row {index}")
        if any(type(value) is not int for value in row):
            raise TypeError(f"bad field type on row {index}")
        if $invalid:
            raise ValueError(f"invalid values on row {index}")


def decode_batch(payload):
    if not isinstance(payload, dict):
        raise TypeError("a batch is a mapping")
    rows = payload["rows"]
    setting = payload[POLICY_KEY]
    validate_rows(rows)
    validate_setting(setting)
    return {"id": str(payload["id"]), "rows": rows, POLICY_KEY: setting}
'''

EXPORT = '''"""Batch export contract for $title.

The stable archive contains the source rows and the quoted integer, so a
consumer can detect a policy change without replacing their original inputs.
Previews are a separate format and must never enter the production archive.
"""

from collections import Counter
from hashlib import sha256
import json

from .ingest import $first_name
from .policy import $second_name
from .schema import POLICY_KEY, decode_batch
from .service import quote, reprice

SCHEMA_VERSION = 2


def canonical(payload):
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(payload):
    return sha256(canonical(payload).encode("utf-8")).hexdigest()


def archive_row(batch):
    validated = decode_batch(batch)
    result = quote(validated)
    payload = {
        "version": SCHEMA_VERSION,
        "source": validated,
        "result": result,
    }
    return {"digest": digest(payload), "payload": payload}


def read_archive(line):
    record = json.loads(line)
    payload = record["payload"]
    if digest(payload) != record["digest"]:
        raise ValueError("checksum mismatch")
    if payload["version"] != SCHEMA_VERSION:
        raise ValueError("unexpected version")
    validated = decode_batch(payload["source"])
    if payload["result"]["id"] != validated["id"]:
        raise ValueError("batch id mismatch")
    return validated, payload["result"]


def write_archive(batches, stream):
    """Write each unique ID exactly once and return counts for the manifest."""
    seen = set()
    rows = 0
    totals = 0
    for batch in batches:
        record = archive_row(batch)
        result = record["payload"]["result"]
        if result["id"] in seen:
            raise ValueError("duplicate batch")
        seen.add(result["id"])
        rows += result["items"]
        totals += result["value"]
        stream.write(canonical(record) + "\\n")
    return {"count": len(seen), "items": rows, "value": totals}


def replay_archive(lines):
    """Report changes to the result without silently modifying archived rows."""
    for index, line in enumerate(lines, 1):
        batch, previous = read_archive(line)
        current = quote(batch)
        yield {
            "line": index,
            "id": batch["id"],
            "before": previous["value"],
            "after": current["value"],
            "changed": current != previous,
        }


def scenario_rows(lines, alternate):
    for line in lines:
        batch, previous = read_archive(line)
        comparison = reprice(batch, alternate)
        yield {
            "id": batch["id"],
            "archived": previous["value"],
            "current": comparison["previous"],
            "alternative": comparison["proposed"],
            "parameter": POLICY_KEY,
        }


def verify_groups(lines):
    """Reconcile archives grouped by the configured policy value."""
    counts = Counter()
    totals = Counter()
    drift = []
    for line in lines:
        batch, reported = read_archive(line)
        setting = batch[POLICY_KEY]
        normalized = $first_name(batch["rows"])
        value = $second_name(normalized, setting)
        counts[setting] += 1
        totals[setting] += value
        if value != reported["value"]:
            drift.append(batch["id"])
    return {
        "counts": dict(counts),
        "totals": dict(totals),
        "changed": drift,
    }


def export_changes(lines, stream, include_unchanged=False):
    """Send change details to the batch review service."""
    changed = 0
    emitted = 0
    for comparison in replay_archive(lines):
        if comparison["changed"]:
            changed += 1
        elif not include_unchanged:
            continue
        stream.write(canonical(comparison) + "\\n")
        emitted += 1
    return {"written": emitted, "changed": changed}


def migrate_legacy(lines):
    """Upgrade old source-only records and retain original line numbers."""
    for number, line in enumerate(lines, 1):
        source = json.loads(line)
        if "payload" in source:
            raise ValueError(f"line {number} already migrated")
        batch = {
            "id": source["batch_id"],
            "rows": source["records"],
            POLICY_KEY: source["setting"],
        }
        yield number, canonical(archive_row(batch))
'''

RULES = '''# $title

The service accepts a batch as a list of rows. A compact row is a list of integers in this order.

$fields

## Normalization

$first_signature

$first_rule

## Settlement

$second_signature

$second_rule

## Compatibility

The dashboard preview still uses the old estimates and is allowed to disagree with the final statement. The batch API, page collector, scenario comparison and archived replay use the production functions. An empty upload is a valid input. Keep the intermediate result as a list of integers, including for a single value. Every policy result must be an integer. A client may request a different setting on the same in-memory batch, so inputs must survive repeated calls unchanged. Public signatures, schema validation, archive layout and preview behavior must stay compatible across this release.
'''

PREVIEW = '''"""Interactive preview service. Deliberately separate from invoice processing."""
from .service import dashboard_preview


def compare_previews(records, factors):
    return [dashboard_preview(records, factor) for factor in factors]
'''


def build(case, *, invalid_row=None):
    invalid = dict(freight='min(row) < 0', outages='row[0] > row[1]', royalties='row[0] < 0',
                   courier='any(abs(value) > 100000 for value in row)', metering='not 0 <= row[1] < 100',
                   invoices='row[0] not in (1, 2) or row[1] <= 0')
    data = dict(title=case.title, fields=repr(case.fields), parameter=case.parameter,
                first_name=case.first.name, second_name=case.second.name,
                first=case.first.source, second=case.second.source,
                first_signature=case.first.signature, second_signature=case.second.signature,
                first_rule=case.first.contract, second_rule=case.second.contract,
                low=int(case.parameter in ('limit', 'width')),
                high=100 if case.parameter == 'percent' else None,
                invalid=invalid_row if invalid_row is not None else invalid[case.name])
    templates = [(case.name+'/ingest.py', INGEST), (case.name+'/policy.py', POLICY),
                 (case.name+'/service.py', SERVICE), ('docs/rules.md', RULES),
                 (case.name+'/export.py', EXPORT), (case.name+'/schema.py', SCHEMA),
                 (case.name+'/preview.py', PREVIEW), (case.name+'/__init__.py', '')]
    files = {k:Template(v).substitute(data) for k,v in templates}
    targets, context = list(files)[:2], list(files)[2:6]
    rows, setting = case.example
    example = case.second.fn(case.first.fn(rows), setting)
    prompt = (f'Fix {targets[0]} and {targets[1]} together. '
              f'Repair {case.first.name} and {case.second.name} only. '
              f'Review {", ".join(context)}. '
              'Use the production rules from the document and keep the old preview behavior. '
              'Preserve signatures and inputs. Keep both functions self-contained with basic '
              'Python operations and no imports or calls to other project functions. '
              f'The batch service should return {example} from process({rows!r}, {setting}).')
    return dict(name=case.name,prompt=prompt,files=files,targets=targets,context=context)
