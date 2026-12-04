---
applyTo: "services/**/*.java,services/**/pom.xml,pom.xml"
---

# Backend instructions

- Preserve domain, application, API, and infrastructure boundaries.
- Keep domain code free of Spring dependencies where practical.
- Use Flyway for schema changes; never edit a released migration.
- Use PostgreSQL/Testcontainers when changed repository behavior needs database proof.
- Add ArchUnit coverage when changed boundaries lack adequate existing coverage.
- Use structured logs and propagate correlation context.
