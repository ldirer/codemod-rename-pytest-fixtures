# flake8: noqa
# isort: skip_file
import os

import pycountry
from sqlalchemy import or_
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.company_autocomplete import CompanyAutocomplete
from app.schemas.company import CompanySearchResponse
from app.schemas.company import SubjectValues
from app.third_party_api_connectors.companies_house.client import CompaniesHouseClient
from app.third_party_api_connectors.kompany.client import KompanyClient
from app.utils.countries import CountryEnum


def in_house_search(
    search_term: str, country: CountryEnum, skip: int, limit: int, db: Session
) -> list[CompanySearchResponse]:
    results = db.scalars(
        select(CompanyAutocomplete)
        .where(
            or_(
                CompanyAutocomplete.search_name.like(f"{search_term}%"),
                CompanyAutocomplete.registration_number.like(f"{search_term}%"),
            ),
            CompanyAutocomplete.country == country,
        )
        .order_by(CompanyAutocomplete.name)
        .offset(skip)
        .limit(limit)
    ).all()

    return results


def companies_house_search(search_term: str, skip: int, limit: int) -> list[CompanySearchResponse]:
    companies_house_client = CompaniesHouseClient(api_key=os.environ["COMPANIES_HOUSE_API_KEY"])
    companies = companies_house_client.search(search_term=search_term, skip=skip, limit=limit)

    return [CompanySearchResponse(registration_number=c.company_number, name=c.title) for c in companies]


def kompany_search(
    subject: SubjectValues, search_term: str, country_alpha_3: CountryEnum, skip: int, limit: int
) -> list[CompanySearchResponse]:
    kompany = KompanyClient(api_key=os.environ["KOMPANY_API_KEY"])
    country_alpha_2 = pycountry.countries.get(alpha_3=country_alpha_3).alpha_2

    if subject == "registration_number":
        # TODO maybe add pagination even if it's unlikely that we'll have more than a page full
        # of results
        companies = kompany.search_by_number(country_alpha_2=country_alpha_2, local_number=search_term).items
    else:
        # Kompany doesn't offer to skip or offset so we have manually skip it
        companies = kompany.search_by_name(country_alpha_2=country_alpha_2, name=search_term, limit=skip + limit)

    start = skip
    end = skip + limit
    return [CompanySearchResponse(name=c.name, registration_number=c.registration_number) for c in companies[start:end]]
