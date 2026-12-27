"""Integration tests for Backend API.

Integration tests validate end-to-end system behavior across:
- API layer
- Application layer
- Database layer
- Cache layer (Redis)
- Messaging layer
- Background workers
- Email integration

Testing Philosophy:
- Use REAL infrastructure (DB, Redis, messaging)
- Mock only external providers (email)
- Validate complete request-to-response flows
- Test async operations end-to-end
- Ensure data consistency across layers
"""
