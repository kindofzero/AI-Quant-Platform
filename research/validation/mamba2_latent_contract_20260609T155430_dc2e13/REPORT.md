# Mamba2 Latent State Contract Audit mamba2_latent_contract_20260609T155430_dc2e13

- Status: passed
- Results inspected: 5

| Status | Device | Features | Sequence | d_model | Windows | Schema Hash |
|---|---|---:|---:|---:|---:|---|
| passed | cuda | 238 | 128 | 96 | 30000 | `cb00c96890f1` |
| passed | cuda | 232 | 128 | 96 | 30000 | `fbd8ec0b0120` |
| passed | cuda | 212 | 128 | 96 | 30000 | `92ae379a7f5a` |
| passed | cuda | 208 | 128 | 96 | 29873 | `8c0de6f4f349` |
| passed | cuda | 212 | 128 | 96 | 9105 | `884438638844` |

## Required Runtime Outputs

- `mamba2_state_0..N`, trend/chop/vol-expansion probabilities, uncertainty, embedding norm.
- This audit defines the contract; a separate ablation must prove trading utility before promotion.
