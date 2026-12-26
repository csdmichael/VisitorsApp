# Azure consumption and value estimate

This is a **planning scenario**, not actual billed or recognized Azure consumed
revenue (ACR), a quote, or a capacity guarantee. Amounts are USD, pay-as-you-go,
before taxes, discounts and support. Validate region, model availability, workload,
network design and prices in the [Azure pricing calculator](https://azure.microsoft.com/en-us/pricing/calculator/)
before approval. Estimated annual ACR below is 12 times a steady monthly Azure
consumption estimate; realized ACR depends on actual eligible billed consumption.

## Workload assumptions

| Input | Development | QA | Production |
|---|---:|---:|---:|
| Sites | 2 | 4 | 10 |
| Visits per site per month | 100 | 250 | 1,000 |
| Total monthly visits | 200 | 1,000 | 10,000 |
| Optional AI requests per month | 100 | 250 | 2,000 |

Visits are transactions, not necessarily distinct people. Environments are
independent and resources are shared across sites within each environment.
Assume 730 compute hours and 30 SQL billing days per month. App Service pricing
is West US 2; SQL pricing is West US 3, matching the current split. Other services
are budget allowances, not verified meter quotations. AI assumes East US
Global deployment eligibility; confirm data-residency requirements and model
availability. No service is provisioned merely by this estimate.

## Monthly matrix

| Microsoft Azure service | Development | QA | Production | Basis and scope |
|---|---:|---:|---:|---|
| Linux App Service plan, shared UI and API | $12.41 | $12.41 | $58.40 | One B1 each in dev/QA at $0.017/hour; one S1 in production at $0.08/hour. Production S1 is a proposed upgrade; the template currently creates B1. |
| Azure SQL logical server and database | $4.83 | $4.83 | $14.52 | Server has no separate charge; one Basic database at $0.161/day in dev/QA, one proposed S0 at $0.4839/day in production. Template currently creates Basic. |
| SQL private endpoint, private DNS and network traffic | $16.00 | $16.00 | $16.00 | Per-environment planning allowance for endpoint hours, DNS zone/queries and modest data transfer, including cross-region traffic. VNet integration itself is included in the plan. |
| Migration VM, OS disk and public egress IP | $8.00 | $8.00 | $10.00 | Allowance for a deallocated D2as_v7 runner, persistent 32-GB standard OS disk and Standard public IP, plus approximately 4/4/8 compute hours. VM compute stops only when deallocated. |
| Azure Communication Services email | $0.25 | $0.50 | $2.00 | Allowance for approximately 500/1,000/4,000 OTP emails; validate sender/domain, delivery and usage rates. Existing ACS can be shared; allocate costs to avoid double counting. |
| Azure Monitor / Application Insights | $2.00 | $4.00 | $12.00 | Proposed log-ingestion/retention budgets, not currently provisioned by the template. |
| Azure Key Vault | $0.10 | $0.10 | $0.50 | Optional allowance for standard operations; current SQL and ACS use managed identity. |
| Azure AI / Foundry model inference | $0.06 | $0.15 | $1.20 | **Future Phase 2 only**; 2,000 input and 500 output tokens/request, GPT-4o-mini Global at $0.15/million input and $0.60/million output tokens. No provisioned throughput. |
| **Total per month** | **$43.65** | **$45.99** | **$114.62** | **All three environments: $204.26/month** |
| **Annualized estimate** | **$523.80** | **$551.88** | **$1,375.44** | **All environments: $2,451.12/year** |

The AI calculation is `(requests × 2,000 / 1,000,000 × $0.15) +
(requests × 500 / 1,000,000 × $0.60)`, or $0.0006/request. Actual
prompts, model, grounding, retries, filters and deployment type change the bill.
Model lifecycle and regional eligibility must be rechecked before implementation.
Copilot Studio, Microsoft 365 / Agent 365, AI gateway, search, agent hosting,
security products and their licenses are **not included**; the future architecture
is conceptual and has no agreed implementation. Additional redundancy, extra
instances, WAF/private app ingress, backup retention, disaster recovery, egress,
larger databases, premium support and implementation labor are also excluded.
These omissions mean the total is **not a complete production quotation**.

The B1/Basic resources and private network are described in
[the main README](../README.md#azure-infrastructure); this estimate adds
proposed services and different production tiers rather than asserting they exist.
Set budgets and alerts and measure usage under realistic concurrent load before
raising the number of sites or visitors. The matrix is a cost model, not proof
that these SKUs handle 10,000 visits or any particular peak.

## Illustrative hours saved and scaling

Assume each production visit saves a net **45 seconds of staff time** versus the
current manual process and staff time costs **$25/hour fully loaded**. These
are hypotheses, not measured outcomes or guaranteed payroll reductions:

| Production scenario | Monthly visits | Hours saved (`visits × 45 / 3,600`) | Gross time value (`hours × $25`) |
|---|---:|---:|---:|
| 5 sites × 500 visits | 2,500 | 31.25 | $781.25 |
| 10 sites × 1,000 visits | 10,000 | 125 | $3,125.00 |
| 20 sites × 1,000 visits | 20,000 | 250 | $6,250.00 |

In the 10-site example, the illustrative $3,125/month gross labor value less
the **production-only** $114.62/month Azure estimate is $3,010.38/month;
less all three environments it is $2,920.74/month. Neither number includes
implementation, licenses or the exclusions above. Time saved is not Azure
revenue and should not be added to ACR. Larger scenarios may require higher
tiers, additional workers and network capacity; do not assume the same cost.
Replace the time assumption with observed before/after workflow measurements.

## Price references

- [Azure Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices):
  public Consumption meters queried December 26, 2026: West US 2
  `Azure App Service Basic Plan - Linux` B1 and `Standard Plan - Linux` S1;
  West US 3 `SQL Database Single Basic` B and `Single Standard` S0.
  The SQL daily rates are per database for the named SKU, not per DTU to
  multiply again.
- [Azure OpenAI pricing](https://azure.microsoft.com/en-us/pricing/details/azure-openai/):
  GPT-4o-mini-0718 Global standard input/output per million tokens.
- [App Service VNet integration](https://learn.microsoft.com/en-us/azure/app-service/overview-vnet-integration):
  supported tiers and inclusion in plan charges.
- [Azure pricing calculator](https://azure.microsoft.com/en-us/pricing/calculator/):
  price private networking, email, VM, monitoring, storage and any omitted services
  for the selected subscription and region.
