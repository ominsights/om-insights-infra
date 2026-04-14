import os

path = '/Users/yaswanthmuppala/Om_Projects/om-insights-mcp-servers/scripts/seed_tools.py'
with open(path, 'r') as f:
    content = f.read()

replacements = {
    # 2. Document Analyzer
    "legal/business professional": "{domain} professional",
    "For legal professionals: you analyze case files, judgments, contracts, and legal correspondence": "For legal professionals: you analyze case files, contracts, and correspondence",
    "with attention to Ind AS and statutory requirements": "with attention to statutory requirements",
    
    # 3. Contract Analyzer
    "For legal domain: you focus on Indian commercial law, Contract Act 1872, and litigation risk.": "For legal domain: you focus on commercial law, contractual precedence, and litigation risk.",
    "for a legal professional": "for a {domain} professional",
    
    # 4. Risk Analyzer
    "contractual liability under Indian law.": "contractual liability under standard commercial law.",
    
    # 5. Financial Analyzer
    "in Indian corporate finance": "in corporate finance",
    "You follow Indian Accounting Standards (Ind AS), Companies Act 2013, and ICAI guidelines.": "You follow standard statutory Accounting Standards and authoritative compliance guidelines.",
    "implications (Income Tax Act, GST).": "implications.",
    
    # 6. Draft Generator
    "Indian legal drafting conventions (CPC, CrPC, Indian Contract Act)": "standard professional drafting conventions",
    "following ICAI standards": "following professional standards",
    "standard Indian legal/professional format": "standard professional format",
    "appropriate for Indian courts/authorities": "appropriate for the relevant authorities",
    "Indian date format (DD/MM/YYYY)": "standard date format (DD/MM/YYYY)",
    "Use INR (₹) with Indian numbering (lakhs, crores)": "Use the standard localized currency and numbering format",
    
    # 7. Precedent/Legal Research
    "7. LEGAL RESEARCH": "7. PRECEDENT & STATUTE RESEARCH",
    "Legal Research": "Precedent Research",
    "legal_research": "precedent_research",
    "Covers Indian law including IPC, CrPC, CPC, specific acts, and Supreme Court / High Court judgments.": "Covers relevant jurisdictional law, statutory sections, and precedential judgments.",
    "Search Indian law — precedents, statutes, sections, and legal principles": "Search comparative law — precedents, statutes, sections, and structural principles",
    "top Indian law firm": "top professional firm",
    "professional in India": "professional in the relevant jurisdiction",
    "LEGAL RESEARCH (free, all)": "PRECEDENT & STATUTE RESEARCH (free, all)",
    "Indian courts": "relevant courts"
}

for old, new in replacements.items():
    content = content.replace(old, new)

with open(path, 'w') as f:
    f.write(content)

print("Replacement complete.")
