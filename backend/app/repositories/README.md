# app/repositories/

Data-access layer. All SQLAlchemy query logic lives here.

One repository module per aggregate/domain (faculty, courses, offerings, …).

Services call repositories; routers never query the DB directly.
