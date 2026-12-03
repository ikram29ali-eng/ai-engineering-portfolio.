# Ikram Ali — Engineering Portfolio

I work on reliability problems where the details matter. I start with an issue someone has reported, reproduce it, and write tests that show what the change does.

## XRPL payment recovery · Draft PR #4107

Yut0Miura asked for a runnable example that shows how to recover payments missed during a WebSocket disconnect. I worked on a JavaScript example that listens for new notifications while it checks validated ledger history. It stores each payment by its transaction hash and saves its progress only after it finishes checking the full range.

### Run the offline demo

Use Git and Node.js 22.13 or later. The demo runs offline after checkout and uses simulated ledger events and a temporary SQLite database.

```sh
git clone --depth 1 --filter=blob:none --sparse --branch draft-payment-recovery-4076 \
  https://github.com/ikram29ali-eng/xrpl-dev-portal.git xrpl-payment-recovery-demo
cd xrpl-payment-recovery-demo
git sparse-checkout set _code-samples/monitor-payments-websocket/js
node _code-samples/monitor-payments-websocket/js/recovery-demo.cjs
```

| Approach | Payments recorded | XRP counted |
| --- | --- | --- |
| Live notifications only | 1 of 3 | 0.5 XRP |
| Replay without checking for duplicates | 4 records, counting one payment twice | 4.5 XRP |
| Draft recovery code | All 3, each once | 4 XRP |

The demo also checks that an interrupted replay leaves the checkpoint at the last completed ledger. Add `--json` to the final command to see the saved transaction hashes and checkpoint. [Demo notes at the tested revision](https://github.com/ikram29ali-eng/xrpl-dev-portal/blob/5800bbdeb3ed52753a3636e1ef05e9e83a93e8bc/_code-samples/monitor-payments-websocket/js/RECOVERY-DRAFT.md#run-the-recovery-demo).

### Standalone server tests

I tested the three cases Yut0Miura called out on a standalone XRP Ledger server (`rippled` 3.4.1).

- **Multiple payments in one ledger.** The monitor recovered all 25 payments across three pages of transaction history.
- **Overlap between live notifications and history.** The same payment came through both paths and produced one stored record.
- **Restart during replay.** I stopped the monitor after the first page. It picked up from its saved checkpoint and recovered all 25 payments without duplicate records.

All 22 unit and storage tests passed from a fresh checkout. The example records observed payments. Customer balance updates are handled by the application that uses it.

**Status — Open draft.** [Issue #4076](https://github.com/XRPLF/xrpl-dev-portal/issues/4076) · [Draft PR #4107 and test results](https://github.com/XRPLF/xrpl-dev-portal/pull/4107)

## XRPL AMM validation · Draft PR #3632

Nabe reported that some automated market maker deposit and withdrawal inputs pass the JavaScript library’s checks and then get rejected by the server. I worked on validation that catches the mode and field combinations earlier, while the developer is still building the transaction.

I compared the draft’s validation results against a standalone XRPL server across 304 field combinations and seven flag and fee boundary cases. The outcomes matched the expectations in the test. The `xrpl.js` unit suite also passed all 1,500 tests. The stricter validation changes what the library accepts, so the release decision is still up for maintainer review.

**Status — Open draft.** [Issue #3579](https://github.com/XRPLF/xrpl.js/issues/3579) · [Draft PR #3632 and test results](https://github.com/XRPLF/xrpl.js/pull/3632)
