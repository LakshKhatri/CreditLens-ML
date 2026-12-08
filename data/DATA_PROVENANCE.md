# Dataset attribution and scope

Original data: AER `CreditCard`, 1,319 credit-card applications, sourced from W. H. Greene, *Econometric Analysis*, 5th ed., 2003, Table F21.4. AER authors: Christian Kleiber and Achim Zeileis. AER is distributed under GPL-2 or GPL-3: https://cran.r-project.org/package=AER . Variable documentation: https://search.r-project.org/CRAN/refmans/AER/html/CreditCard.html .

The original local table and the original-only experimental extract retain these terms. The extract adds the project's split, source_application_id and row_origin columns. It preserves recorded encodings and does not adjust disputed dependents semantics. Income uses USD 10,000 units, unlike raw API annual USD inputs.

The expanded local CSV is excluded from Git because the generation and rights provenance of its synthetic additions cannot be verified. No synthetic rows were used in training or evaluation. Historical metadata retains its original filename/checksum; it is not the checksum of this extract.

Household PPP metadata comes from World Bank WDI, indicator PA.NUS.PRVT.PP; data files retain source URL, retrieval date, year and value. This frozen factor is used to preserve the verified application behavior, not asserted to be the latest factor.
