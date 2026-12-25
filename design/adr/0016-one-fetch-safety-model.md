---
status: accepted
date: 2026-12-25
tracking: seor#7 (fp SEOR-rqwlrldt); answers SITE-cggvsike
---

# ADR 0016: ssrfr, robotstxtr and sitemapr share one fetch-safety model

Accepted by the maintainer on 2026-12-25: all six decisions, and a new release
order (see "Order of releases"). Decision 1 reverses the "always strict" rule of
2026-12-02.

## Context

Three packages guard their outbound requests, and their settings were designed
one package at a time. ssrfr does the guarded fetch. robotstxtr and sitemapr
each build an ssrfr policy, and sitemapr also asks robotstxtr whether robots.txt
allows a URL.

The behavior below was run on 2026-12-25, offline or against 127.0.0.1, with the
real packages: sitemapr `8cd6505` (batch 8, not merged), robotstxtr `e87a364c`
(`main`) and ssrfr `20f401c` (batch 7, not merged).

### What each package has

| | ssrfr | robotstxtr | sitemapr |
|---|---|---|---|
| Where | arguments of `ssrf_policy()` | arguments of the functions that fetch | fields of `request_policy()` |
| Level | none; `allow_downgrade = FALSE` | `safety_level`: `"strict"` (default), `"crawler"` | the same two values and default |
| What `"crawler"` adds | – | follows `https` to `http`; labels an internal address `unreachable_local` | follows `https` to `http` |
| Reopening an address | `allow_ranges` | `fetch_allow_ranges` | `fetch_allow_ranges` |
| Cloud metadata | reopened only by `allow_provider_endpoints` (addresses) and `allow_hosts` (names) | never | never |
| Off switch | none | none (`ssrf_guard` goes in 0.4.0) | none |
| Ports | 80 and 443 | all | all |
| A refusal | `code`, one of 26 | `safety_block_reason`: ssrfr's code, except `https_downgrade` for `downgrade` | a condition with `reason`; findings `FETCH_SSRF_BLOCKED`, `PAGE_SSRF_BLOCKED`, `ROBOTS_INDETERMINATE` |
| Login and own headers | dropped at the first other origin; `carry` names headers that may cross | takes none, sends none | sent to the site the caller named; elsewhere only `carry` headers, never a login |

Between packages, sitemapr hands robotstxtr the URLs, the robots product token,
the ruleset and the matcher. It hands over no level, no range, no User-Agent and
no login.

### Where a user gets a contradiction

1. **Level.** A site redirects `https` to `http`. With
   `request_policy(safety_level = "crawler")` the sitemap is read, and each of
   its URLs then gets "robots.txt … could not be evaluated". robotstxtr asked
   directly at `"crawler"` reads the same file and answers `disallow`.
2. **Range.** A staging host is at 10.20.0.7 and `fetch_allow_ranges` lists its
   network. The sitemap is read; robots.txt on the same host is refused.
3. **Guard.** With robotstxtr 0.3.1, the version on CRAN, it is the other way
   round. sitemapr refuses `http://localhost:<port>/` at its default settings,
   and its robots check requests `/robots.txt` from that same address. 0.3.1
   looks only at how a host is written and never at the address its name leads
   to. ssrfr checks the address.
4. **User-Agent.** One call identifies itself twice: the sitemap request carries
   the caller's `user_agent`, the robots.txt request `robotstxtr/<version>`.
5. **Login.** An audit from the site root reads robots.txt with the caller's
   login (200), then asks for it again without. If the site answers 401, the
   rules are "undetermined". If it sends the check to a login page, or answers
   404, the check finds no rules and reports nothing, although sitemapr has read
   a rule that blocks a listed page.
6. **Words.** One refused internal address is `private` in ssrfr, in
   robotstxtr's `safety_block_reason` and in sitemapr's condition. On an
   inspected page, and in the rows of `sitemap_tree()`, sitemapr drops the code.
   In a robots finding it says `ssrf_blocked`, or `redirect_error` for a
   downgrade.
7. **Silence.** `audit_sitemap(x, from = "root")` on a site whose own address is
   refused reports no finding and no problem. The refusal shows only as
   `blocked` in the tree. The same site given by its sitemap's address is an
   error that says why. A time-out, or a 401 at the first request, can leave the
   same empty report.

### What is released

ssrfr 1.0.0 and robotstxtr 0.3.1 are on CRAN; sitemapr is not. `git grep` on
robotstxtr's tag `v0.3.1` finds no `safety_level`, `fetch_allow_ranges` or
`unreachable_local`, so those names are free until 0.4.0. `ssrf_guard`,
`ssrf_blocked`, `safety_block_reason`, `safety_refused` and `https_downgrade`
are released.

## Decision

> The safety settings a caller gives apply to every request that call leads to,
> in whichever package makes it. What a caller adds (headers, a login) goes to
> the site they named, or to everything in a file they supplied, and to any
> other site only if they ask. A refusal says that it is one, and carries
> ssrfr's reason code.

### 1. The caller's settings follow the call

sitemapr passes its `safety_level` and `fetch_allow_ranges` to robotstxtr's
robots check, and as `fetch_user_agent` the User-Agent it sends itself (a
`User-Agent` header in the policy wins over the argument, as in its own
requests). robotstxtr passes the first two to ssrfr, as it does now. Nothing
travels upward.

Timeouts, retries, throttling, and size and redirect limits are not safety
settings, and stay with each package. sitemapr's help says so.

**This reverses a decision.** On 2026-12-02 the maintainer ruled that the robots
check is "always strict"
([sitemapr ADR-013 §7](https://gitlab.com/bart-turczynski/sitemapr/-/blob/main/docs/decisions/ADR-013-ssrfr-fetch-path.md)).
That rule ends here: sitemapr now has the settings, and the check follows them.
The mapping in
[ADR-011 §1](https://gitlab.com/bart-turczynski/sitemapr/-/blob/main/docs/decisions/ADR-011-robots-safety-level-and-cut-file-meaning.md)
stands: a robots.txt that is `unreachable_local` gives `ROBOTS_INDETERMINATE`.
ADR-011 also asks that such a finding then say which level produced it. It need
not: both levels refuse the same addresses, with the same code.

**What it opens.** A range the caller lists is then open to the robots check as
well. sitemapr asks every host that the sitemap lists for `/robots.txt`, however
few pages it inspects, and follows redirects. So any site the sitemap lists can
send that request to any path and port on an address in the range. Today the
sitemaps can do that, by their redirects and index entries, and so can inspected
pages; the other listed sites can't. The request is a GET without a login, and
the answer is read as robots.txt rules. Without a listed range nothing is opened.
The help for `fetch_allow_ranges` says this, and advises the smallest range that
works.

*Rejected:* passing only the ranges (contradiction 1 stays); keeping "always
strict", documented as today (1, 2 and 4 stay).

### 2. sitemapr asks only a robotstxtr that uses ssrfr

A robotstxtr that takes `safety_level` and `fetch_allow_ranges` fetches through
ssrfr. sitemapr looks for those arguments. When the installed version lacks
them, sitemapr makes no robots.txt request through it. It skips the check with
the warning it already gives when robotstxtr is not installed
(`sitemapr_robots_unavailable`), naming the version it needs. Rules that a
caller supplies as text are still evaluated for the site they belong to, because
nothing is fetched; the warning then says that other hosts were not checked.

So contradiction 3 can't occur, and no setting is dropped in silence.

**The check stays although robotstxtr 0.4.0 is released first.** sitemapr's
`Suggests` then asks for `robotstxtr (>= 0.4.0)`, but R doesn't enforce that when
sitemapr is installed or loaded. Someone who has 0.3.1 and installs sitemapr
keeps 0.3.1. sitemapr looks for the arguments rather than the version number, so
that a development version that has them works too.

*Rejected:* using 0.3.1 as it is, which leaves the robots check outside the
guard that sitemapr's help promises for every request; running it only when the
caller set neither a level nor a range, which leaves the same gap at the
defaults.

### 3. A login stays with the site it was given for

robotstxtr takes no caller headers and no login, and its help says so. A package
that sends credentials needs rules for where they go. sitemapr has them
(sitemapr#115); a second set in robotstxtr would be a second thing to get wrong.

So the robots check asks as a crawler does: with the caller's User-Agent, and
without any other header or login of theirs, `carry` included. That answer is the
result, with one exception. When the site answers 401 or 403, and sitemapr has
read that robots.txt with the caller's login or headers while looking for
sitemaps, the check uses the text it has. That is what a caller gets today by
passing the file as `robots_txt`.

Any other answer stands, also a redirect, a 404 or a page that is not a
robots.txt. sitemapr can't tell a login page from a site that shows crawlers
something else, and a guess could hide a site that blocks every crawler.

**The result says what was left out.** When sitemapr's own requests to a site
carry the caller's login or a header, and that site's robots.txt was requested
without it, the result says so once for that site, whatever the answer was. It
names the header, never its value, as `FETCH_HEADER_HELD_BACK` does. When
sitemapr has read that robots.txt with the login, and the check got something
else, the result says that too. When only a sitemap was named, it gives the call
that reads both:
`audit_sitemap(<site>, from = "root", checks = "robots", policy = <the policy>)`.

A site is a scheme, a host and a port. So a login for `https://client.test` isn't
sent to `https://www.client.test` or to `http://client.test`, for robots.txt or
for anything else.

*Rejected:* a `headers` argument in robotstxtr (above); using the login's copy
whenever there is one. That would hide a live site that blocks every crawler,
and skip the ruleset's own reading of a fetched file, such as Yandex's size
limit. *Left for later, and additive:* sitemapr reading the named site's
robots.txt itself when only a sitemap was named.

### 4. `"crawler"` means one thing, and a refusal says why

`"crawler"` follows a redirect from `https` to `http`, in every package. It
opens no address that `"strict"` refuses. The redirect's target is checked like
any other hop. It carries no login; a header the caller named in `carry` goes
along, readable on the way.

An internal address is **refused** at both levels. sitemapr keeps
`FETCH_SSRF_BLOCKED` and `PAGE_SSRF_BLOCKED` for it. robotstxtr keeps
`unreachable_local` beside the reason code, because there the label says how an
engine reads the case (its ADR 0001 §3).

Every refusal carries ssrfr's code, unchanged, in a field a program can read.
Package words such as `FETCH_SSRF_BLOCKED` and `safety_refused` say what the
refusal did to the result; the code says why.

- **sitemapr** puts the code in a field of its own in a finding's evidence, in
  the rows of `sitemap_tree()` and `audit_tree()`, in the problems of
  `read_sitemaps()` and in the result of `probe_url()`. A robots finding for a
  refused robots.txt says "refused" and gives the code in place of
  `ssrf_blocked` or `redirect_error`.
- **sitemapr** names the host that was refused, which after a redirect is not
  the one the caller typed. For its own requests it also names the address, so
  that the caller sees which range to list. robotstxtr's results don't hold the
  address, so a robots finding gives the host only.
- **sitemapr** says why when an audit from the root could read nothing:
  `FETCH_SSRF_BLOCKED` when the site's own address was refused, and otherwise the
  status or failure, with whether the login was sent.
- **robotstxtr** keeps `https_downgrade` as its one other spelling, documented
  as ssrfr's `downgrade`. It is in the released version, and stored crawl data
  uses the column. sitemapr translates it, so its users see only `downgrade`.

**sitemapr doesn't call two kinds of code a refusal,** as today. A URL that ssrfr
can't read (`parse`, `malformed-address`) is a failed fetch in its findings for
sitemaps and index children; its findings for pages and robots.txt, and the rows
of its site discovery, don't say that yet, and follow, with the code. Too many
redirects (`redirect-limit`) has findings of its own. robotstxtr's released
`safety_refused` for an unreadable URL stays.

*Rejected:* the 2026-12-21 draft's proposal that sitemapr report an internal
address as "failed to fetch" at `"crawler"`. It contradicts the maintainer's
rule of 2026-11-15 that a refused fetch is reported as refused (sitemapr ADR-013
§3), and hides from the caller that listing the range is the remedy. Also
rejected: one new set of words for all three packages, which would break
robotstxtr's released columns and gain nothing over the code.

### 5. Names and places are frozen as they are

`safety_level` and `fetch_allow_ranges` in robotstxtr and sitemapr;
`allow_downgrade` and `allow_ranges` in ssrfr. The prefix `fetch_` keeps a
network range apart from a robots.txt `Allow` rule. The names become fixed with
the first CRAN release that carries them: robotstxtr 0.4.0 and sitemapr 0.0.1.

sitemapr keeps both on `request_policy()`, which every fetching function already
takes. That answers SITE-cggvsike. robotstxtr has no such object and keeps
arguments. sitemapr's help says that `mode = "strict"` (how a sitemap is judged)
and `safety_level = "strict"` (what a fetch may do) are unrelated.

*Rejected:* renaming either to match ssrfr's names. It is free today and removes
no contradiction.

### 6. No package has an off switch

To reach an internal host, a caller lists its range. That names what is opened,
and cloud metadata addresses stay refused, even with `0.0.0.0/0` and `::/0`
listed. The help shows the case people meet first: a local server needs
`c("127.0.0.0/8", "::1/128")`, because `localhost` usually has both addresses.

**This contradicts ssrfr's contract as written.** The corollary of INV-14 in
`ssrfr-v1.md`, and decision 1 of ssrfr's ADR 0007, say a consumer should offer
one switch that disables the guard, like `ssrf_guard = FALSE` in robotstxtr and
sitemapr. sitemapr has removed its switch, and robotstxtr's goes in 0.4.0
(robotstxtr#58). The corollary is amended: a consumer SHOULD offer named ranges,
and SHOULD NOT offer a switch. ssrfr's other mentions of the switch
(`r-binding.md`, `ARCHITECTURE.md`, its threat model, a dated note in ADR 0007)
follow.

*Rejected:* bringing the switch back to match the contract.

## Consequences

### What each package changes

| Package | Change | Breaks existing code? |
|---|---|---|
| sitemapr | Decisions 1 to 4, help for 5, dated notes in ADR-011 and ADR-013 | No: never released |
| robotstxtr | Help text only: no caller headers, `https_downgrade` is ssrfr's `downgrade`, the ranges for a local server | No. Removing `ssrf_guard` does break users of 0.3.1, and was decided in robotstxtr#58 |
| ssrfr | Its contract and documents: the off switch | No: this ADR needs no code change there |

sitemapr's changes should land before 0.0.1. After it, each would change
released behavior.

### Order of releases

ssrfr 1.1.0, then robotstxtr 0.4.0, then sitemapr 0.0.1 (maintainer,
2026-12-25). Until then sitemapr came second. Its first users on CRAN would have
had no robots check that fetches until robotstxtr 0.4.0 followed.

The new order gives them one from the start, and people who use robotstxtr
directly get ssrfr's guard sooner. Nothing in robotstxtr needs sitemapr. The
cost: sitemapr now waits for robotstxtr 0.4.0, and so do the releases that wait
for sitemapr.

### Standing rules

- A package that calls another member on a user's behalf passes on the user's
  level, ranges and User-Agent, or doesn't make the call and says so.
- No member gains an argument that disables the guard.
- No member reports a refusal without ssrfr's code.
- A new level is a change to this ADR, not to one package.

### Who may see a reason code

A code such as `private` tells a reader that a name leads to an internal address.
That is right for the person who runs the audit. A service that checks URLs for
strangers must keep the whole finding to itself, with the code, the host and the
address, and give the same answer for a refused request as for a failed one
(ssrfr's contract §6.4). The help of `request_policy()` says so.

### When to revisit

- A third package starts fetching for users.
- A user needs an internal host that no range can name.
- Many sitemap-only audits run behind a login: then sitemapr should read the
  named site's robots.txt itself (decision 3).
