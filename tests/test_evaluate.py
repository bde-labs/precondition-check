import io
import random
import unittest

from precondition_check.cli import main


BASE = 'method: GET\nexists: yes\netag: "abc"\n'
DATE = 'Sun, 06 Nov 1994 08:49:37 GMT'
EARLY = 'Sun, 06 Nov 1994 08:49:36 GMT'


class EvaluateTests(unittest.TestCase):
    def run_case(self, text=BASE, args=None, code=0, output=None, error=''):
        out, err = io.StringIO(), io.StringIO()
        actual = main(args if args is not None else ['evaluate', 'file'], out, err, lambda path: text)
        self.assertEqual((actual, err.getvalue()), (code, error))
        if output is not None:
            self.assertEqual(out.getvalue(), output)
        if code == 2:
            self.assertEqual(out.getvalue(), '')
        return out.getvalue()

    def unreadable(self, text, reason, args=None):
        self.run_case(text, args, 2, error='unreadable: ' + reason + '\n')

    def verdict(self, text, preferred=200, section='13.2.2-6', notes=(), observed=None, result=None, classification=None, code=0, args=None):
        output = 'preferred: %s\nsection: %s\n' % (preferred, section)
        output += ''.join('note: ' + note + '\n' for note in notes)
        if observed is not None:
            output += 'observed: %s\nresult: %s\nclass: %s\n' % (observed, result, classification)
        self.run_case(text, args, code, output)

    def invalid(self, text, field, code='list-bad'):
        self.run_case(text, code=1, output='error: %s\nfield: %s\n' % (code, field))

    def test_command_missing(self): self.unreadable('', 'command', [])
    def test_command_unknown(self): self.unreadable('', 'command', ['bogus'])
    def test_evaluate_argc(self): self.unreadable('', 'command', ['evaluate', 'x', 'y'])
    def test_compare_argc(self): self.unreadable('', 'command', ['compare', '"a"'])
    def test_method_missing(self): self.unreadable('exists: yes\n', 'method-missing')
    def test_method_empty(self): self.unreadable('method:\nexists: yes\n', 'method-empty')
    def test_method_bad(self): self.unreadable('method: FOO\nexists: yes\n', 'method-bad')
    def test_exists_missing(self): self.unreadable('method: GET\n', 'exists-missing')
    def test_exists_empty(self): self.unreadable('method: GET\nexists:\n', 'exists-empty')
    def test_exists_bad(self): self.unreadable('method: GET\nexists: maybe\n', 'exists-bad')
    def test_exists_conflict(self): self.unreadable('method: GET\nexists: no\netag: "x"\n', 'exists-conflict')
    def test_status_without_empty(self): self.unreadable('method: GET\nexists: yes\netag: "abc"\nstatus-without:\n', 'status-without-empty')
    def test_status_without_bad(self):
        for value in ('99', '600'): self.unreadable('method: GET\nexists: yes\netag: "abc"\nstatus-without: ' + value, 'status-without-bad')
    def test_observed_empty(self): self.unreadable('method: GET\nexists: yes\netag: "abc"\nobserved-status:\n', 'observed-status-empty')
    def test_observed_bad(self): self.unreadable('method: GET\nexists: yes\netag: "abc"\nobserved-status: 999\n', 'observed-status-bad')
    def test_observed_conflict(self): self.unreadable('method: GET\nexists: yes\netag: "abc"\nobserved-status: 412\n', 'observed-conflict', ['evaluate', 'x', '--observed-status', '200'])
    def test_now_empty(self): self.unreadable('method: GET\nexists: yes\netag: "abc"\nnow:\n', 'now-empty')
    def test_now_bad(self): self.unreadable('method: GET\nexists: yes\netag: "abc"\nnow: Sunday, 06-Nov-94 08:49:37 GMT\n', 'now-bad')
    def test_header_dup(self): self.unreadable('method: GET\nexists: yes\netag: "abc"\netag: "x"\n', 'header-dup')
    def test_header_unknown(self): self.unreadable('method: GET\nexists: yes\netag: "abc"\nhost: x\n', 'header-unknown')
    def test_header_line(self):
        for line in ('Method: GET', 'missing colon'): self.unreadable(line, 'header-line')
    def test_header_ctl(self):
        for char in ('\r', '\x7f', '\u0100'): self.unreadable('method: GET\nexists: yes\netag: "abc"\nrange: x' + char + 'y', 'header-ctl')
    def test_empty(self): self.unreadable('', 'empty')
    def test_too_large(self): self.unreadable('a' * 65537, 'too-large')
    def test_line_long(self): self.unreadable('a' * 8193, 'line-long')
    def test_nul(self): self.unreadable('method: GET\nexists: yes\netag: "abc"\n\0', 'nul')
    def test_compare_tag_bad_unquoted(self):
        self.unreadable('', 'tag-bad', ['compare', 'abc', '"a"'])
        for suffix in (' ', '\t'):
            self.unreadable('', 'tag-bad', ['compare', '"a"' + suffix, '"a"'])
            self.unreadable('', 'tag-bad', ['compare', '"a"', 'W/"a"' + suffix])
        self.compare('"a,b"', '"a,b"', 'match', 'match')
    def test_compare_tag_bad_star(self): self.unreadable('', 'tag-bad', ['compare', '*', '"a"'])
    def test_opener_io(self):
        def opener(path): raise OSError()
        out, err = io.StringIO(), io.StringIO()
        self.assertEqual(main(['evaluate', 'x'], out, err, opener), 2)
        self.assertEqual((out.getvalue(), err.getvalue()), ('', 'unreadable: io\n'))
    def compare(self, a, b, strong, weak):
        self.run_case(args=['compare', a, b], output='strong: ' + strong + '\nweak: ' + weak + '\n')
    def test_table3_weak_weak_same(self): self.compare('W/"1"', 'W/"1"', 'no-match', 'match')
    def test_table3_weak_weak_diff(self): self.compare('W/"1"', 'W/"2"', 'no-match', 'no-match')
    def test_table3_weak_strong(self): self.compare('W/"1"', '"1"', 'no-match', 'match')
    def test_table3_strong_strong(self): self.compare('"1"', '"1"', 'match', 'match')
    def test_list_bad_mixed_star(self): self.invalid('method: GET\nexists: yes\netag: "abc"\nif-match: "abc", *\n', 'if-match')
    def test_list_bad_lower_w(self): self.invalid('method: GET\nexists: yes\netag: "abc"\nif-match: w/"abc"\n', 'if-match')
    def test_list_bad_unquoted(self): self.invalid('method: GET\nexists: yes\netag: "abc"\nif-match: abc\n', 'if-match')
    def test_list_bad_inner_quote(self): self.invalid('method: GET\nexists: yes\netag: "abc"\nif-match: "a"b"\n', 'if-match')
    def test_etag_bad_star(self): self.invalid('method: GET\nexists: yes\netag: *\n', 'etag', 'etag-bad')
    def test_etag_bad_two(self): self.invalid('method: GET\nexists: yes\netag: "a", "b"\n', 'etag', 'etag-bad')
    def test_date_bad_last_modified(self): self.invalid('method: GET\nexists: yes\netag: "abc"\nlast-modified: bad\n', 'last-modified', 'date-bad')
    def test_date_bad_date_field(self): self.invalid('method: GET\nexists: yes\netag: "abc"\ndate: not-a-date\n', 'date', 'date-bad')
    def test_range_out_of_scope(self): self.invalid('method: GET\nexists: yes\netag: "abc"\nrange: x\nif-range: x\n', 'if-range', 'range-out-of-scope')
    def test_no_precondition(self): self.verdict(BASE)
    def test_if_match_strong(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "abc"\n')
    def test_if_match_weak_only(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: W/"abc"\n', 412, '13.2.2-1')
    def test_if_match_miss(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "zzz"\n', 412, '13.2.2-1')
    def test_if_match_star_exists(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: *\n')
    def test_if_match_star_absent(self): self.verdict('method: GET\nexists: no\nif-match: *\n', 412, '13.2.2-1')
    def test_if_match_list_htab(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "zzz"\t,\t"abc"\n')
    def test_empty_quoted_tag(self): self.verdict('method: GET\nexists: yes\netag: ""\nif-match: ""\n')
    def test_if_none_match_strong_get(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-none-match: "abc"\n', 304, '13.2.2-3')
    def test_if_none_match_weak_get(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-none-match: W/"abc"\n', 304, '13.2.2-3')
    def test_if_none_match_miss(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-none-match: "zzz"\n')
    def test_if_none_match_star_exists(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-none-match: *\n', 304, '13.2.2-3')
    def test_if_none_match_star_absent_put(self): self.verdict('method: PUT\nexists: no\nif-none-match: *\n')
    def test_if_none_match_put(self): self.verdict(BASE.replace('GET', 'PUT') + 'if-none-match: "abc"\n', 412, '13.2.2-3')
    def test_ius_equal(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nlast-modified: ' + DATE + '\nif-unmodified-since: ' + DATE)
    def test_ius_earlier(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nlast-modified: ' + DATE + '\nif-unmodified-since: ' + EARLY, 412, '13.2.2-2')
    def test_ius_ignored_by_if_match(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "abc"\nif-unmodified-since: ' + EARLY, notes=['field-ignored if-unmodified-since if-match'])
    def test_ims_equal(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nlast-modified: ' + DATE + '\nif-modified-since: ' + DATE, 304, '13.2.2-4')
    def test_ims_earlier(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nlast-modified: ' + DATE + '\nif-modified-since: ' + EARLY)
    def test_ims_ignored_by_if_none_match(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nlast-modified: ' + DATE + '\nif-none-match: "zzz"\nif-modified-since: ' + DATE, notes=['field-ignored if-modified-since if-none-match'])
    def test_ims_bad_date(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-modified-since: not-a-date', notes=['date-ignored if-modified-since not-http-date'])
    def test_ims_list(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-modified-since: ' + DATE + ', ' + DATE, notes=['date-ignored if-modified-since list'])
    def test_ims_post(self): self.verdict(BASE.replace('GET', 'POST') + 'if-modified-since: ' + DATE, notes=['field-ignored if-modified-since method'])
    def test_ims_bad_on_post(self): self.verdict(BASE.replace('GET', 'POST') + 'if-modified-since: bad', notes=['field-ignored if-modified-since method'])
    def test_ims_no_last_modified(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-modified-since: ' + DATE, notes=['field-ignored if-modified-since no-last-modified'])
    def test_ignore_connect(self): self.verdict(BASE.replace('GET', 'CONNECT') + 'if-match: "zzz"', section='13.2.1', notes=['preconditions-ignored method'])
    def test_ignore_options(self): self.verdict(BASE.replace('GET', 'OPTIONS') + 'if-match: "zzz"', section='13.2.1', notes=['preconditions-ignored method'])
    def test_ignore_trace(self): self.verdict(BASE.replace('GET', 'TRACE') + 'if-match: "zzz"', section='13.2.1', notes=['preconditions-ignored method'])
    def test_connect_list_bad(self): self.invalid(BASE.replace('GET', 'CONNECT') + 'if-match: "abc", *', 'if-match')
    def test_status_404(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nstatus-without: 404\nif-match: "zzz"', 404, '13.2.1', ['preconditions-ignored status-without'])
    def test_status_404_bad_date_has_no_date_note(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nstatus-without: 404\nif-modified-since: bad', 404, '13.2.1', ['preconditions-ignored status-without'])
    def test_status_412_still_evaluates(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nstatus-without: 412\nif-match: "zzz"', 412, '13.2.2-1')
    def test_status_201(self): self.verdict(BASE.replace('GET', 'PUT') + 'status-without: 201\nif-match: "abc"', 201)
    def test_observed_bandwidth_deviates(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-none-match: "abc"\nobserved-status: 200', 304, '13.2.2-3', observed=200, result='deviates', classification='bandwidth', code=1)
    def test_observed_ims_allowed(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nlast-modified: ' + DATE + '\nif-modified-since: ' + DATE + '\nobserved-status: 200', 304, '13.2.2-4', observed=200, result='allowed', classification='bandwidth')
    def test_observed_agrees(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "zzz"\nobserved-status: 412', 412, '13.2.2-1', observed=412, result='agrees', classification='none')
    def test_observed_already_applied(self): self.verdict(BASE.replace('GET', 'PUT') + 'if-match: "zzz"\nobserved-status: 200', 412, '13.2.2-1', observed=200, result='allowed', classification='already-applied')
    def test_observed_lost_update(self): self.verdict(BASE.replace('GET', 'PUT') + 'if-none-match: "abc"\nobserved-status: 200', 412, '13.2.2-3', observed=200, result='deviates', classification='lost-update', code=1)
    def test_observed_get_other(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "zzz"\nobserved-status: 200', 412, '13.2.2-1', observed=200, result='deviates', classification='other', code=1)
    def test_range_only(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nrange: x', notes=['range-ignored no-if-range'])
    def test_if_range_only(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-range: x', notes=['range-ignored no-range'])
    def test_range_loses_to_412(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "zzz"\nrange: x\nif-range: x', 412, '13.2.2-1')
    def test_head_star(self): self.verdict(BASE.replace('GET', 'HEAD') + 'if-none-match: *', 304, '13.2.2-3')
    def test_comma_inside_quotes(self): self.verdict('method: GET\nexists: yes\netag: "a,b"\nif-match: "a,b"')
    def test_obs_text(self): self.verdict('method: GET\nexists: yes\netag: "\xff"\nif-none-match: W/"\xff"', 304, '13.2.2-3')
    def test_weekday(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-modified-since: Mon, 06 Nov 1994 08:49:37 GMT', notes=['date-ignored if-modified-since weekday'])
    def test_rfc850_no_now(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-modified-since: Sunday, 06-Nov-94 08:49:37 GMT', notes=['date-ignored if-modified-since two-digit-year'])
    def test_rfc850_now_1994(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nnow: ' + DATE + '\nlast-modified: ' + DATE + '\nif-modified-since: Sunday, 06-Nov-94 08:49:37 GMT', 304, '13.2.2-4')
    def test_rfc850_1977(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nnow: Thu, 01 Jan 2026 00:00:00 GMT\nlast-modified: Sat, 01 Jan 1977 00:00:00 GMT\nif-modified-since: Saturday, 01-Jan-77 00:00:00 GMT', 304, '13.2.2-4')
    def test_rfc850_2076_weekday(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nnow: Thu, 01 Jan 2026 00:00:00 GMT\nlast-modified: Thu, 01 Jan 1976 00:00:00 GMT\nif-modified-since: Thursday, 01-Jan-76 00:00:00 GMT', notes=['date-ignored if-modified-since weekday'])
    def test_asctime_two_spaces(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nlast-modified: ' + DATE + '\nif-modified-since: Sun Nov  6 08:49:37 1994', 304, '13.2.2-4')
    def test_asctime_one_space(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-modified-since: Sun Nov 6 08:49:37 1994', notes=['date-ignored if-modified-since not-http-date'])
    def test_leap_equal(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nlast-modified: Sun, 06 Nov 1994 23:59:60 GMT\nif-modified-since: Sun, 06 Nov 1994 23:59:60 GMT', 304, '13.2.2-4')
    def test_leap_bad_second(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-modified-since: Sun, 06 Nov 1994 08:49:60 GMT', notes=['date-ignored if-modified-since impossible'])
    def test_second_61(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-modified-since: Sun, 06 Nov 1994 08:49:61 GMT', notes=['date-ignored if-modified-since not-http-date'])
    def test_backslash_literal(self): self.verdict('method: GET\nexists: yes\netag: "a\\b"\nif-match: "a\\b"')
    def test_true_if_match_then_if_none_match(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "abc"\nif-none-match: "abc"', 304, '13.2.2-3')
    def test_false_if_match_stops(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "zzz"\nif-none-match: "zzz"', 412, '13.2.2-1')
    def test_bad_ius_hidden_by_if_match(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "abc"\nif-unmodified-since: Mon, 06 Nov 1994 08:49:37 GMT\nif-none-match: "abc"', 304, '13.2.2-3', ['field-ignored if-unmodified-since if-match'])
    def test_if_match_without_etag(self): self.verdict('method: GET\nexists: yes\nif-match: "abc"', 412, '13.2.2-1')
    def test_date_field_does_not_change_status(self): self.verdict('method: GET\nexists: yes\netag: "abc"\ndate: ' + DATE)
    def test_crlf(self): self.verdict(('method: GET\nexists: yes\netag: "abc"\nif-match: "abc"\n').replace('\n', '\r\n'))
    def test_flag_observed_match(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "zzz"\nobserved-status: 412', 412, '13.2.2-1', observed=412, result='agrees', classification='none', args=['evaluate', 'x', '--observed-status', '412'])
    def test_note_order(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-match: "abc"\nif-unmodified-since: bad\nif-none-match: "zzz"\nif-modified-since: bad\nrange: x', notes=['field-ignored if-unmodified-since if-match', 'field-ignored if-modified-since if-none-match', 'range-ignored no-if-range'])
    def test_fuzz_does_not_raise(self):
        rng = random.Random(9110)
        for _ in range(200):
            value = ''.join(chr(rng.randrange(128)) for _ in range(rng.randrange(80)))
            for args in (['evaluate', 'x'], ['lint', 'x'], ['compare', value, value]):
                self.assertIn(main(args, io.StringIO(), io.StringIO(), lambda path: value), (0, 1, 2))
    def test_ius_bad_date(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-unmodified-since: not-a-date', notes=['date-ignored if-unmodified-since not-http-date'])
    def test_ius_no_last_modified(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-unmodified-since: ' + DATE, notes=['field-ignored if-unmodified-since no-last-modified'])
    def test_range_not_get(self):
        for field in ('range', 'if-range'): self.verdict(BASE.replace('GET', 'POST') + field + ': 1', notes=['range-ignored not-get'])
    def test_evaluate_missing_file(self): self.unreadable('', 'command', ['evaluate'])
    def test_observed_flag_missing_value(self): self.unreadable('', 'command', ['evaluate', 'x', '--observed-status'])
    def test_observed_ius_already_applied(self): self.verdict(BASE.replace('GET', 'PUT') + 'last-modified: ' + DATE + '\nif-unmodified-since: ' + EARLY + '\nobserved-status: 200', 412, '13.2.2-2', observed=200, result='allowed', classification='already-applied')
    def test_etag_htab(self): self.invalid('method: GET\nexists: yes\netag: "a\tb"', 'etag')
    def test_asctime_pair_is_list(self): self.verdict('method: GET\nexists: yes\netag: "abc"\nif-modified-since: Sun Nov  6 08:49:37 1994, Sun Nov  6 08:49:37 1994', notes=['date-ignored if-modified-since list'])
