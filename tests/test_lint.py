import io
import unittest

from precondition_check.cli import main


BASE = 'method: PUT\nseen-exists: yes\n'
DATE = 'Sun, 06 Nov 1994 08:49:37 GMT'
IUS = 'if-unmodified-since: ' + DATE + '\n'
LM = 'seen-last-modified: ' + DATE + '\n'
SD = 'seen-date: Sun, 06 Nov 1994 08:49:38 GMT\n'


class LintTests(unittest.TestCase):
    def run_case(self, text, code, output='', error='', args=None):
        out, err = io.StringIO(), io.StringIO()
        result = main(['lint', 'file'] if args is None else args, out, err, lambda path: text)
        self.assertEqual((result, out.getvalue(), err.getvalue()), (code, output, error))

    def verdict(self, text, value, notes=()):
        self.run_case(text, 0 if value in ('protected', 'protected-create') else 1,
                      'lint: ' + value + '\n' + ''.join('note: ' + n + '\n' for n in notes))

    def unreadable(self, text, reason, args=None):
        self.run_case(text, 2, error='unreadable: ' + reason + '\n', args=args)

    def test_lint_unprotected(self): self.verdict(BASE, 'unprotected')
    def test_lint_weak_only(self): self.verdict(BASE + 'if-match: W/"abc"\n', 'never-matches')
    def test_lint_protected(self): self.verdict(BASE + 'seen-etag: "abc"\nif-match: "abc"\n', 'protected')
    def test_lint_tag_differs(self): self.verdict(BASE + 'seen-etag: "abc"\nif-match: "zzz"\n', 'protected', ('tag-differs',))
    def test_lint_star_exists(self): self.verdict(BASE + 'if-match: *\n', 'protected')
    def test_lint_star_absent(self): self.verdict('method: PUT\nseen-exists: no\nif-match: *\n', 'never-matches')
    def test_lint_create_exists(self): self.verdict(BASE + 'if-none-match: *\n', 'protected-create')
    def test_lint_create_absent(self): self.verdict('method: PUT\nseen-exists: no\nif-none-match: *\n', 'protected-create')
    def test_lint_weak_date_no_seen_date(self): self.verdict(BASE + IUS + LM, 'weak-date-guard')
    def test_lint_one_second_protected(self): self.verdict(BASE + IUS + LM + SD, 'protected')
    def test_lint_equal_dates_weak(self): self.verdict(BASE + IUS + LM + 'seen-date: ' + DATE + '\n', 'weak-date-guard')
    def test_lint_etag_beats_one_second(self): self.verdict(BASE + IUS + LM + SD + 'seen-etag: "abc"\n', 'weak-date-guard')
    def test_lint_bad_ius(self): self.verdict(BASE + 'if-unmodified-since: not-a-date\n', 'unprotected', ('date-ignored if-unmodified-since not-http-date',))
    def test_lint_weak_if_match_beats_star(self): self.verdict(BASE + 'if-match: W/"abc"\nif-none-match: *\n', 'never-matches')
    def test_lint_get_method_bad(self): self.unreadable('method: GET\nseen-exists: yes\n', 'method-bad')
    def test_lint_ims_only(self): self.verdict('method: POST\nseen-exists: yes\nif-modified-since: x\n', 'unprotected', ('modified-since-not-a-guard',))
    def test_lint_specific_if_none_match(self): self.verdict(BASE + 'if-none-match: "abc"\n', 'unprotected', ('none-match-not-a-guard',))
    def test_lint_leap_holds(self): self.verdict(BASE + IUS + 'seen-last-modified: Sun, 06 Nov 1994 23:59:59 GMT\nseen-date: Sun, 06 Nov 1994 23:59:60 GMT\n', 'protected')
    def test_lint_leap_rolls(self): self.verdict(BASE + IUS + 'seen-last-modified: Sun, 06 Nov 1994 23:59:60 GMT\nseen-date: Mon, 07 Nov 1994 00:00:00 GMT\n', 'protected')
    def test_lint_exists_conflict(self): self.unreadable('method: PUT\nseen-exists: no\nseen-etag: "abc"\n', 'exists-conflict')
    def test_lint_list_bad(self): self.run_case(BASE + 'if-match: "abc", *\n', 1, 'error: list-bad\nfield: if-match\n')
    def test_lint_date_bad_seen(self): self.run_case(BASE + 'seen-date: invalid\n', 1, 'error: date-bad\nfield: seen-date\n')
    def test_lint_both_notes(self): self.verdict(BASE + 'if-none-match: "abc"\nif-modified-since: x\n', 'unprotected', ('none-match-not-a-guard', 'modified-since-not-a-guard'))
    def test_lint_seen_exists_missing(self): self.unreadable('method: PUT\n', 'seen-exists-missing')
    def test_lint_seen_exists_empty(self): self.unreadable('method: PUT\nseen-exists:\n', 'seen-exists-empty')
    def test_lint_seen_exists_bad(self): self.unreadable('method: PUT\nseen-exists: maybe\n', 'seen-exists-bad')
    def test_lint_method_missing(self): self.unreadable('seen-exists: yes\n', 'method-missing')
    def test_lint_argc(self):
        for args in (['lint'], ['lint', 'file', 'extra']): self.unreadable(BASE, 'command', args)
    def test_lint_etag_bad(self):
        for value in ('*', 'invalid'):
            self.run_case(BASE + 'seen-etag: ' + value + '\n', 1, 'error: etag-bad\nfield: seen-etag\n')
    def test_lint_method_empty(self): self.unreadable('method:\nseen-exists: yes\n', 'method-empty')
    def test_lint_weak_date_no_seen_last_modified(self): self.verdict(BASE + IUS + SD, 'weak-date-guard')
