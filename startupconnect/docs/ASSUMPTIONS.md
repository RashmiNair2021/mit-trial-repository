# Assumptions

1. **First deployment is a single-university pilot** (PDF roadmap phase 4): hundreds to a few thousand users and one
   VM. The design does not target national scale yet.
2. **No real scheme data ships with the code.** Collecting and verifying real schemes is an operational task for
   the university team, through the admin workflow. All shipped schemes are synthetic.
3. **Scheme rules are maintained by trained reviewers.** The engine is only as correct as the rules they encode from
   official guidelines.
4. **English first.** The UI and parser handle English; Indian-language support is on the roadmap.
5. **Currency is INR**, and amounts are stored as numbers in rupees. International schemes record their own
   currency in the funding details.
6. **"State" means an Indian state or union territory**; international users choose a country.
7. **Email is the only external notification channel.** SMS and WhatsApp are out of scope, because they require
   phone numbers and provider agreements.
8. **Local LLM by default.** CPU inference of a ~3B model is acceptable for an assistant that is not on the critical
   path, since search and eligibility never wait for it.
9. **Institution admins are staff of one institution** and see only aggregated data for consenting members of that
   institution.
10. **Demo password and demo accounts** exist only in `SC_DATA_MODE=demo`. Operators switch to production mode for
    real users.
11. **Time zone.** Deadlines are dates, interpreted as Indian Standard Time; reminders are computed by date.
12. **No legal compliance is claimed.** The DPDP-aware design must be reviewed by counsel before launch.
13. **Persona details** (Ananya, Dr. Meera, Arjun) follow the PDF's narrative. Their profiles and projects are
    invented test data.
