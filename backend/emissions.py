from typing import Dict, List

# UN FAOSTAT Food Wastage Footprint GHG multipliers (kg CO2e per kg edible food saved)
FAOSTAT_FACTORS: Dict[str, float] = {
    "Dairy": 3.2,
    "Vegetables": 1.4,
    "Fruits": 0.8,
    "Poultry": 4.5,
    "Fish": 3.8,
    "Eggs": 2.7,
}

# Landfill methane avoidance factors (kg CO2e per kg spoiled biomass diverted from landfill)
DIVERSION_CO2E_FACTORS: Dict[str, float] = {
    "biogas": 1.05,
    "compost": 0.88,
    "ngo_donation": 1.80,
    "animal_feed": 0.92,
}

BIOGAS_KWH_PER_KG = 0.2204
COMPOST_KG_PER_KG = 0.3487


def get_emission_factor(category: str) -> float:
    return FAOSTAT_FACTORS.get(category, 2.0)


def calculate_co2e_kg(category: str, quantity_kg: float) -> float:
    return round(quantity_kg * get_emission_factor(category), 3)


def calculate_diversion_impact(partner_type: str, diverted_kg: float) -> Dict[str, float]:
    kwh = round(diverted_kg * BIOGAS_KWH_PER_KG, 1) if partner_type == "biogas" else 0.0
    compost = round(diverted_kg * COMPOST_KG_PER_KG, 1) if partner_type == "compost" else 0.0
    co2e_kg = round(diverted_kg * DIVERSION_CO2E_FACTORS.get(partner_type, 0.95), 2)
    return {
        "bio_energy_kwh": kwh,
        "compost_kg": compost,
        "co2e_avoided_kg": co2e_kg,
    }


def build_emissions_summary(
    category_savings_kg: Dict[str, float],
    circular_diverted_kg: float = 2904.0,
) -> Dict:
    breakdown: List[Dict] = []
    total_saved_kg = 0.0
    total_co2e_kg = 0.0

    for category, saved_kg in category_savings_kg.items():
        factor = get_emission_factor(category)
        co2e_kg = round(saved_kg * factor, 2)
        total_saved_kg += saved_kg
        total_co2e_kg += co2e_kg
        breakdown.append(
            {
                "category": category,
                "food_saved_kg": round(saved_kg, 2),
                "faostat_factor_kg_co2e_per_kg": factor,
                "co2e_avoided_kg": co2e_kg,
                "co2e_avoided_tonnes": round(co2e_kg / 1000.0, 4),
            }
        )

    biogas_kg = round(circular_diverted_kg * 0.60, 1)
    compost_kg_in = round(circular_diverted_kg * 0.40, 1)
    biogas_kwh = round(biogas_kg * BIOGAS_KWH_PER_KG, 1)
    compost_out_kg = round(compost_kg_in * COMPOST_KG_PER_KG, 1)
    methane_avoided_tonnes = round((biogas_kg * 1.05 + compost_kg_in * 0.88) / 1000.0, 2)
    edible_co2e_tonnes = round(total_co2e_kg / 1000.0, 2)

    return {
        "standard": "UN FAOSTAT Food Wastage Footprint (SDG 12.3 Aligned)",
        "total_food_saved_kg": round(total_saved_kg, 2),
        "total_co2e_avoided_kg": round(total_co2e_kg, 2),
        "total_co2e_avoided_tonnes": edible_co2e_tonnes,
        "circular_recovery": {
            "diverted_kg": round(circular_diverted_kg, 1),
            "biogas_input_kg": biogas_kg,
            "compost_input_kg": compost_kg_in,
            "biogas_kwh": biogas_kwh,
            "compost_output_kg": compost_out_kg,
            "avoided_landfill_methane_tonnes": methane_avoided_tonnes,
            "combined_co2e_avoided_tonnes": round(edible_co2e_tonnes + methane_avoided_tonnes, 2),
        },
        "equivalencies": {
            "car_km_avoided": int(round((edible_co2e_tonnes + methane_avoided_tonnes) * 4050)),
            "dhaka_trees_year": int(round((edible_co2e_tonnes + methane_avoided_tonnes) * 46)),
            "homes_powered_days": int(round(biogas_kwh / 8.5)),
        },
        "factors": FAOSTAT_FACTORS,
        "category_breakdown": breakdown,
    }
