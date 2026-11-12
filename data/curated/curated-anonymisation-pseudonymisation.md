# Anonymisation and pseudonymisation: what the difference actually is

## Pseudonymisation

Pseudonymisation replaces direct identifiers with a substitute value, such as a random user ID. The record still exists and can be re-linked to the person by whoever holds the mapping key. It reduces exposure: an analyst working with pseudonymised data does not see names or phone numbers. It is not anonymisation, because the data remains personal data under most legal definitions since re-identification remains possible.

A common failure is using a reversible transformation such as hashing an email address or a phone number. Hashed identifiers are pseudonymous, not anonymous, because the original can be recovered by hashing candidate values. Phone numbers are especially easy to brute-force.

## Anonymisation

Anonymisation aims to make re-identification not reasonably possible. That normally requires more than removing a name column. Techniques include:

- **Removing or generalising quasi-identifiers:** replacing exact age with an age band, a full postcode with a region, and exact timestamps with dates.
- **Aggregation:** reporting counts and averages rather than individual rows.
- **k-anonymity:** ensuring each combination of quasi-identifiers appears for at least k people.
- **Differential privacy:** adding calibrated noise so that the presence of any one individual barely changes published results.

Anonymisation is a process, not a one-time edit. Released datasets can be attacked by joining them with other data, and the risk depends on what else is publicly available.

## Why the distinction matters

Under India's DPDP Act, 2023, personal data means data about an identifiable individual; data that has been anonymised in a way that makes identification no longer possible falls outside that definition. Pseudonymised data does not automatically fall outside it. Other jurisdictions take a similarly risk-based approach. Practically, this means a company cannot claim a dataset is out of scope by hashing one identifier.

## How to think about it

Ask who can re-link the record, with what data, and how easily. If re-linking requires holding a secret key, treat the data as pseudonymised and protect it as personal data. If the released dataset cannot be re-linked even by joining with publicly available information, discuss it as anonymised — and revisit that judgement as new datasets appear.

## Important limitations

No anonymisation is permanent or absolute. Small groups, unique combinations of traits, and longitudinal records all make re-identification easier. Aggregate statistics can leak information about individuals in some circumstances.

Educational information only. For a specific dataset or legal obligation, consult the official text and a qualified professional.
