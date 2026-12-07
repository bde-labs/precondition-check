import datetime

from .cli import Invalid, Unreadable, date_value, strong, tags


LINT_FIELDS = frozenset(('method', 'seen-exists', 'seen-etag',
                         'seen-last-modified', 'seen-date', 'now', 'if-match',
                         'if-none-match', 'if-unmodified-since', 'if-modified-since'))


def lint(fields):
    for key, values in (('method', ('PUT', 'POST', 'PATCH', 'DELETE')),
                        ('seen-exists', ('yes', 'no'))):
        if key not in fields:
            raise Unreadable(key + '-missing')
        if not fields[key]:
            raise Unreadable(key + '-empty')
        if fields[key] not in values:
            raise Unreadable(key + '-bad')
    if fields['seen-exists'] == 'no' and ('seen-etag' in fields or 'seen-last-modified' in fields):
        raise Unreadable('exists-conflict')

    now = None
    if 'now' in fields:
        if not fields['now']:
            raise Unreadable('now-empty')
        value, reason = date_value(fields['now'], allow_rfc=False)
        if reason:
            raise Unreadable('now-bad')
        now = datetime.datetime(*value[:5], min(value[5], 59))
    parsed = {}
    for key in ('seen-etag', 'if-match', 'if-none-match'):
        if key in fields:
            try:
                parsed[key] = tags(fields[key])
            except ValueError:
                raise Invalid('etag-bad' if key == 'seen-etag' else 'list-bad', key)
            if key == 'seen-etag' and (parsed[key] == '*' or len(parsed[key]) != 1):
                raise Invalid('etag-bad', key)
    for key in ('seen-last-modified', 'seen-date'):
        if key in fields:
            parsed[key], reason = date_value(fields[key], now)
            if reason:
                raise Invalid('date-bad', key)

    notes = []
    if 'if-match' in parsed:
        value = parsed['if-match']
        if value == '*':
            verdict = 'protected' if fields['seen-exists'] == 'yes' else 'never-matches'
        elif any(not tag[0] for tag in value):
            verdict = 'protected'
            if 'seen-etag' in parsed and not any(strong(tag, parsed['seen-etag'][0]) for tag in value):
                notes.append('tag-differs')
        else:
            verdict = 'never-matches'
    elif 'if-unmodified-since' in fields:
        _, reason = date_value(fields['if-unmodified-since'], now)
        if reason:
            verdict = 'unprotected'
            notes.append('date-ignored if-unmodified-since ' + reason)
        elif ('seen-etag' not in parsed and 'seen-date' in parsed and
              'seen-last-modified' in parsed and parsed['seen-date'] > parsed['seen-last-modified']):
            verdict = 'protected'
        else:
            verdict = 'weak-date-guard'
    elif parsed.get('if-none-match') == '*':
        verdict = 'protected-create'
    else:
        verdict = 'unprotected'
        if 'if-none-match' in parsed:
            notes.append('none-match-not-a-guard')
        if 'if-modified-since' in fields:
            notes.append('modified-since-not-a-guard')
    output = 'lint: ' + verdict + '\n' + ''.join('note: ' + note + '\n' for note in notes)
    return (0 if verdict in ('protected', 'protected-create') else 1), output
