import datetime
import re
import sys


class Unreadable(Exception):
    pass


class Invalid(Exception):
    def __init__(self, code, field):
        self.code = code
        self.field = field


FIELDS = frozenset(('method', 'exists', 'etag', 'last-modified', 'date', 'now',
                    'status-without', 'if-match', 'if-none-match',
                    'if-modified-since', 'if-unmodified-since',
                    'observed-status', 'range', 'if-range'))
METHODS = frozenset(('GET', 'HEAD', 'PUT', 'POST', 'PATCH', 'DELETE',
                     'CONNECT', 'OPTIONS', 'TRACE'))
SHORT = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
LONG = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')
MONTHS = ('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec')
TIME = r'([01][0-9]|2[0-3]):([0-5][0-9]):([0-5][0-9]|60)'
IMF = re.compile(r'(Mon|Tue|Wed|Thu|Fri|Sat|Sun), ([0-9]{2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) ([0-9]{4}) ' + TIME + r' GMT\Z')
RFC850 = re.compile(r'(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday), ([0-9]{2})-(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)-([0-9]{2}) ' + TIME + r' GMT\Z')
ASCTIME = re.compile(r'(Mon|Tue|Wed|Thu|Fri|Sat|Sun) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) ( [0-9]|[0-9]{2}) ' + TIME + r' ([0-9]{4})\Z')


def date_value(value, now=None, allow_rfc=True):
    commas = value.count(',')
    if commas >= 2 or (commas == 1 and value.split(',', 1)[0].strip() not in SHORT + LONG):
        return None, 'list'
    kind = 'asctime' if not commas else ('imf' if value.split(',', 1)[0] in SHORT else 'rfc')
    match = (ASCTIME if kind == 'asctime' else IMF if kind == 'imf' else RFC850).fullmatch(value)
    if not match:
        return None, 'not-http-date'
    parts = match.groups()
    if kind == 'asctime':
        weekday, month, day, hour, minute, second, year = parts
    else:
        weekday, day, month, year, hour, minute, second = parts
    year = int(year)
    if kind == 'rfc':
        if not allow_rfc or now is None:
            return None, 'two-digit-year'
        year += (now.year // 100) * 100
        if year > now.year + 50:
            year -= 100
    try:
        second = int(second)
        if second == 60 and (hour != '23' or minute != '59'):
            return None, 'impossible'
        value = datetime.datetime(year, MONTHS.index(month) + 1, int(day), int(hour), int(minute), min(second, 59))
    except ValueError:
        return None, 'impossible'
    if weekday != (LONG if kind == 'rfc' else SHORT)[value.weekday()]:
        return None, 'weekday'
    # A tuple preserves the leap second between 23:59:59 and the next day.
    return (value.year, value.month, value.day, value.hour, value.minute, second), None


def tags(value):
    if value == '*':
        return '*'
    result = []
    pos = 0
    while pos < len(value):
        weak = value.startswith('W/', pos)
        if weak:
            pos += 2
        if pos >= len(value) or value[pos] != '"':
            raise ValueError()
        pos += 1
        start = pos
        while pos < len(value) and value[pos] != '"':
            c = ord(value[pos])
            if not (c == 33 or 35 <= c <= 126 or 128 <= c <= 255):
                raise ValueError()
            pos += 1
        if pos == len(value):
            raise ValueError()
        result.append((weak, value[start:pos]))
        pos += 1
        while pos < len(value) and value[pos] in ' \t':
            pos += 1
        if pos == len(value):
            break
        if value[pos] != ',':
            raise ValueError()
        pos += 1
        while pos < len(value) and value[pos] in ' \t':
            pos += 1
        if pos == len(value):
            raise ValueError()
    if not result:
        raise ValueError()
    return result


def strong(a, b):
    return not a[0] and not b[0] and a[1] == b[1]


def weak(a, b):
    return a[1] == b[1]


def read_file(path):
    with open(path, 'rb') as stream:
        data = stream.read(65537)
    if len(data) > 65536:
        raise Unreadable('too-large')
    if b'\0' in data:
        raise Unreadable('nul')
    return data.decode('utf-8')


def load(path, opener, allowed=FIELDS):
    text = opener(path)
    if not isinstance(text, str):
        raise Unreadable('io')
    if len(text.encode('utf-8')) > 65536:
        raise Unreadable('too-large')
    if '\0' in text:
        raise Unreadable('nul')
    if not text:
        raise Unreadable('empty')
    fields = {}
    for line in text.split('\n'):
        if line.endswith('\r'):
            line = line[:-1]
        if len(line.encode('utf-8')) > 8192:
            raise Unreadable('line-long')
        if any(ord(c) == 127 or (ord(c) < 32 and c != '\t') or ord(c) > 255 for c in line):
            raise Unreadable('header-ctl')
        if not line:
            continue
        if ':' not in line:
            raise Unreadable('header-line')
        key, value = line.split(':', 1)
        if not key or any(c not in 'abcdefghijklmnopqrstuvwxyz-' for c in key):
            raise Unreadable('header-line')
        if key not in allowed:
            raise Unreadable('header-unknown')
        if key in fields:
            raise Unreadable('header-dup')
        fields[key] = value.strip(' \t')
    return fields


def status(fields, key, default=None):
    if key not in fields:
        return default
    value = fields[key]
    if not value:
        raise Unreadable(key + '-empty')
    if not re.fullmatch(r'[0-9]{3}', value) or not 100 <= int(value) <= 599:
        raise Unreadable(key + '-bad')
    return int(value)


def evaluate(fields, flag):
    for key in ('method', 'exists'):
        if key not in fields:
            raise Unreadable(key + '-missing')
        if not fields[key]:
            raise Unreadable(key + '-empty')
        if fields[key] not in (METHODS if key == 'method' else ('yes', 'no')):
            raise Unreadable(key + '-bad')
    if fields['exists'] == 'no' and ('etag' in fields or 'last-modified' in fields):
        raise Unreadable('exists-conflict')
    if flag is not None:
        if 'observed-status' in fields and fields['observed-status'] != flag:
            raise Unreadable('observed-conflict')
        fields['observed-status'] = flag
    baseline = status(fields, 'status-without', 200)
    observed = status(fields, 'observed-status')
    now = None
    if 'now' in fields:
        if not fields['now']:
            raise Unreadable('now-empty')
        now_tuple, reason = date_value(fields['now'], allow_rfc=False)
        if reason:
            raise Unreadable('now-bad')
        now = datetime.datetime(*now_tuple[:5], min(now_tuple[5], 59))
    parsed = {}
    for key in ('etag', 'if-match', 'if-none-match'):
        if key in fields:
            try:
                parsed[key] = tags(fields[key])
            except ValueError:
                raise Invalid('list-bad', key)
            if key == 'etag' and (parsed[key] == '*' or len(parsed[key]) != 1):
                raise Invalid('etag-bad', key)
    for key in ('last-modified', 'date'):
        if key in fields:
            parsed[key], reason = date_value(fields[key], now)
            if reason:
                raise Invalid('date-bad', key)
    method = fields['method']
    notes = []
    preferred = None
    section = None
    if method in ('CONNECT', 'OPTIONS', 'TRACE'):
        preferred, section = baseline, '13.2.1'
        notes.append('preconditions-ignored method')
    elif not 200 <= baseline <= 299 and baseline != 412:
        preferred, section = baseline, '13.2.1'
        notes.append('preconditions-ignored status-without')
    else:
        stored = parsed.get('etag', [None])[0]
        if 'if-match' in fields:
            value = parsed['if-match']
            matched = fields['exists'] == 'yes' if value == '*' else stored is not None and any(strong(tag, stored) for tag in value)
            if not matched:
                preferred, section = 412, '13.2.2-1'
            elif 'if-unmodified-since' in fields:
                notes.append('field-ignored if-unmodified-since if-match')
        elif 'if-unmodified-since' in fields:
            value, reason = date_value(fields['if-unmodified-since'], now)
            if reason:
                notes.append('date-ignored if-unmodified-since ' + reason)
            elif 'last-modified' not in parsed:
                notes.append('field-ignored if-unmodified-since no-last-modified')
            elif parsed['last-modified'] > value:
                preferred, section = 412, '13.2.2-2'
        if preferred is None and 'if-none-match' in fields:
            if 'if-modified-since' in fields:
                notes.append('field-ignored if-modified-since if-none-match')
            value = parsed['if-none-match']
            matched = fields['exists'] == 'yes' if value == '*' else stored is not None and any(weak(tag, stored) for tag in value)
            if matched:
                preferred, section = (304 if method in ('GET', 'HEAD') else 412), '13.2.2-3'
        elif preferred is None and 'if-modified-since' in fields:
            if method not in ('GET', 'HEAD'):
                notes.append('field-ignored if-modified-since method')
            else:
                value, reason = date_value(fields['if-modified-since'], now)
                if reason:
                    notes.append('date-ignored if-modified-since ' + reason)
                elif 'last-modified' not in parsed:
                    notes.append('field-ignored if-modified-since no-last-modified')
                elif parsed['last-modified'] <= value:
                    preferred, section = 304, '13.2.2-4'
        if preferred is None:
            if method == 'GET' and 'range' in fields and 'if-range' in fields:
                raise Invalid('range-out-of-scope', 'if-range')
            preferred, section = baseline, '13.2.2-6'
            if method != 'GET' and ('range' in fields or 'if-range' in fields):
                notes.append('range-ignored not-get')
            elif 'range' in fields:
                notes.append('range-ignored no-if-range')
            elif 'if-range' in fields:
                notes.append('range-ignored no-range')
    lines = ['preferred: ' + str(preferred), 'section: ' + section]
    lines.extend('note: ' + note for note in notes)
    code = 0
    if observed is not None:
        if observed == preferred:
            result, classification = 'agrees', 'none'
        elif section in ('13.2.2-1', '13.2.2-2') and method in ('POST', 'PUT', 'PATCH', 'DELETE') and 200 <= observed <= 299:
            result, classification = 'allowed', 'already-applied'
        elif section == '13.2.2-4' and observed == 200:
            result, classification = 'allowed', 'bandwidth'
        else:
            result = 'deviates'
            classification = 'bandwidth' if preferred == 304 and observed == 200 else 'lost-update' if section == '13.2.2-3' and method in ('POST', 'PUT', 'PATCH', 'DELETE') and 200 <= observed <= 299 else 'other'
            code = 1
        lines.extend(('observed: ' + str(observed), 'result: ' + result, 'class: ' + classification))
    return code, '\n'.join(lines) + '\n'


def main(argv=None, stdout=None, stderr=None, opener=None):
    argv = sys.argv[1:] if argv is None else argv
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    opener = read_file if opener is None else opener
    try:
        if len(argv) == 3 and argv[0] == 'compare':
            try:
                a, b = tags(argv[1]), tags(argv[2])
                if (a == '*' or b == '*' or len(a) != 1 or len(b) != 1
                        or not argv[1].endswith('"') or not argv[2].endswith('"')):
                    raise ValueError()
            except ValueError:
                raise Unreadable('tag-bad')
            output = 'strong: ' + ('match' if strong(a[0], b[0]) else 'no-match') + '\nweak: ' + ('match' if weak(a[0], b[0]) else 'no-match') + '\n'
            code = 0
        elif len(argv) in (2, 4) and argv[0] == 'evaluate' and (len(argv) == 2 or argv[2] == '--observed-status'):
            code, output = evaluate(load(argv[1], opener), argv[3] if len(argv) == 4 else None)
        elif len(argv) == 2 and argv[0] == 'lint':
            from .lint import LINT_FIELDS, lint
            code, output = lint(load(argv[1], opener, LINT_FIELDS))
        else:
            raise Unreadable('command')
        stdout.write(output)
        return code
    except Invalid as exc:
        stdout.write('error: ' + exc.code + '\nfield: ' + exc.field + '\n')
        return 1
    except Unreadable as exc:
        stderr.write('unreadable: ' + str(exc) + '\n')
        return 2
    except (OSError, UnicodeError, RecursionError, MemoryError):
        stderr.write('unreadable: io\n')
        return 2
