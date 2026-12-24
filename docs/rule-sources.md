# Rule review log

The eight example templates were checked against the IRS pages below on Wednesday, December 23, 2026. The next review is Wednesday, June 23, 2027. Review earlier if an agency revises a source. Effective dates describe the simulation range. They do not certify historical law.

A printed date is carried through verbatim, even on a weekend. An immediate marker stays on the notice date. Domestic calculated windows use the observed federal calendar plus DC Emancipation Day as a planning policy. Publication 509 describes the general timing rule. A roll here does not guarantee additional time on an administrative letter. Check the letter and seek qualified help.

## CP2000

Domestic example. Use 30 days from the notice as a planning estimate. The IRS describes 60 days for people living abroad. Check the reply date on the letter. Only record an extension already approved.

- [IRS · CP2000 series](https://www.irs.gov/individuals/understanding-your-cp2000-series-notice)
- [IRS Topic 652 · Response time](https://www.irs.gov/taxtopics/tc652)
- [IRS Publication 5181 · Additional time](https://www.irs.gov/pub/irs-pdf/p5181.pdf)
- [IRS Publication 509 · Holidays](https://www.irs.gov/publications/p509)
- [OPM · Federal holidays](https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/)

## CP11 / CP12

Track the printed disagreement date. A payment date can be different. This template does not infer a legal window from the notice code.

- [IRS · Understanding CP11](https://www.irs.gov/individuals/understanding-your-cp11-notice)
- [IRS · Understanding CP12](https://www.irs.gov/individuals/understanding-your-cp12-notice)

## CP14

Track the printed payment date. Separate dispute dates and relief provisions are outside this example.

- [IRS · Understanding CP14](https://www.irs.gov/individuals/understanding-your-cp14-notice)

## CP501 / CP503

Use the printed payment date for this stage. Each reminder has its own date.

- [IRS · Understanding CP501](https://www.irs.gov/individuals/understanding-your-cp501-notice)
- [IRS · Understanding CP503](https://www.irs.gov/individuals/understanding-your-cp503-notice)

## CP504

The IRS describes immediate payment. The notice date is an immediate tracking marker only. No levy date or hearing period is inferred.

- [IRS · Understanding CP504](https://www.irs.gov/individuals/understanding-your-cp504-notice)

## LT11 / LETTER 1058 / 1058

For a levy hearing request, day one is the day after the notice date. Missing this window can affect hearing rights. Check the printed deadline and seek professional review.

- [IRS · LT11 and Letter 1058](https://www.irs.gov/individuals/understanding-your-lt11-notice-or-letter-1058)
- [IRS · Collection appeal rights](https://www.irs.gov/irm/part5/irm_05-019-008)
- [IRS · Hearing timeliness](https://www.irs.gov/irm/part8/irm_08-022-005)
- [IRS Publication 509 · Holidays](https://www.irs.gov/publications/p509)
- [OPM · Federal holidays](https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/)

## DEFICIENCY / CP3219A / 90-DAY LETTER / NOTICE OF DEFICIENCY

Professional review essential. This domestic example uses 90 days from mailing. Some international cases use 150 days. The printed petition date and special rules need separate review. No extension is modeled.

- [IRS · Statutory notices of deficiency](https://www.irs.gov/irm/part4/irm_04-008-009)
- [IRS · Understanding CP3219A](https://www.irs.gov/individuals/understanding-your-cp3219a-notice)
- [IRS Publication 509 · Holidays](https://www.irs.gov/publications/p509)
- [OPM · Federal holidays](https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/)

## CP75

Track the document response date from the fictional letter. If a separate appointment exists, record it exactly as scheduled. CP75 alone does not imply an appointment.

- [IRS · Understanding CP75](https://www.irs.gov/individuals/understanding-your-cp75-notice)

## Review procedure

1. Open the notice instructions and underlying timing source. Check scope, trigger, printed dates, window, holiday treatment and exceptions separately. Document uncertainty.
2. Keep issued versions immutable. Update the active definition under a new version. Run migrations against the existing database to preserve the older definition. Keep historical data when restoring databases.
3. Pin boundary expectations independently in the golden cases and explain changed cases in the commit. Run the complete suite and replay stored examples. Get a second review before publishing.
4. Bump the calendar identifier before changing observed-day rules. Keep older calendar rows. A changed engine needs a compatible replay implementation before deployment.
