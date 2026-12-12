SEATTLE_DISTRICTS = {
    "district_1": {
        "keys": ["west seattle", "alki", "admiral", "junction", "delridge", "sodo", "georgetown", "south park", "98116", "98126", "98136", "98106"],
        "neighborhood": "West Seattle",
        "district": "District 1",
        "council_member": "District 1 — Rob Saka",
        "council_email": "rob.saka@seattle.gov",
    },
    "district_2": {
        "keys": ["rainier", "columbia city", "beacon hill", "chinatown", "international district", "othello", "seward park", "98118", "98144", "98108"],
        "neighborhood": "Southeast Seattle",
        "district": "District 2",
        "council_member": "District 2 — Eddie Lin",
        "council_email": "eddie.lin@seattle.gov",
    },
    "district_3": {
        "keys": ["capitol hill", "central district", "montlake", "madison park", "first hill", "pine", "pike", "98122", "98112"],
        "neighborhood": "Capitol Hill",
        "district": "District 3",
        "council_member": "District 3 — Joy Hollingsworth",
        "council_email": "joy.hollingsworth@seattle.gov",
    },
    "district_4": {
        "keys": ["u district", "university", "brooklyn", "wallingford", "ravenna", "laurelhurst", "roosevelt", "sand point", "98105", "98195"],
        "neighborhood": "University District",
        "district": "District 4",
        "council_member": "District 4 — Maritza Rivera",
        "council_email": "maritza.rivera@seattle.gov",
    },
    "district_5": {
        "keys": ["northgate", "lake city", "greenwood", "bitter lake", "licton springs", "maple leaf", "haller lake", "98125", "98133"],
        "neighborhood": "North Seattle",
        "district": "District 5",
        "council_member": "District 5 — Nilu Jenks",
        "council_email": "nilu.jenks@seattle.gov",
    },
    "district_6": {
        "keys": ["ballard", "fremont", "crown hill", "phinney", "green lake", "sunset hill", "market", "leary", "98107", "98103", "98117"],
        "neighborhood": "Ballard",
        "district": "District 6",
        "council_member": "District 6 — Dan Strauss",
        "council_email": "dan.strauss@seattle.gov",
    },
    "district_7": {
        "keys": ["downtown", "belltown", "queen anne", "magnolia", "south lake union", "slu", "pioneer square", "98101", "98109", "98119", "98199", "98121"],
        "neighborhood": "Queen Anne & Downtown",
        "district": "District 7",
        "council_member": "District 7 — Bob Kettle",
        "council_email": "bob.kettle@seattle.gov",
    },
}


def resolve_district(address: str) -> dict[str, str]:
    lower = address.lower()
    for info in SEATTLE_DISTRICTS.values():
        if any(key in lower for key in info["keys"]):
            return {
                "neighborhood": info["neighborhood"],
                "district": info["district"],
                "council_member": info["council_member"],
                "council_email": info["council_email"],
            }
    default = SEATTLE_DISTRICTS["district_6"]
    return {
        "neighborhood": default["neighborhood"],
        "district": default["district"],
        "council_member": default["council_member"],
        "council_email": default["council_email"],
    }
