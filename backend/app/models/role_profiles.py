from typing import Literal

from pydantic import BaseModel


class TransportRoleProfile(BaseModel):
    vehicleType: str = "Tata Ace"
    rcNumber: str = ""
    businessName: str = ""
    transporterType: str = "owner_driver"  # "owner_driver", "fleet_owner", "logistics_partner"
    contactPhone: str = ""
    gstin: str | None = None
    panNumber: str | None = None
    transportLicense: str | None = None
    operatingRoutes: list[str] = []
    operatingStates: list[str] = []
    specializations: list[str] = []
    fleetSize: int = 1
    experienceYears: int = 1
    emergencyAvailable: bool = True
    settlementUpi: str | None = None


class SellerRoleProfile(BaseModel):
    shopName: str
    gstNumber: str | None = None
    apmcLicense: str | None = None
    # Vyapari hub business profile (pre-KYC data entry, V-test gaps).
    businessType: Literal["mandi_trader", "wholesaler", "processor", "retailer", "exporter"] | None = None
    yearsInTrade: int | None = None
    buyingCapacityBand: Literal["under_50k", "50k_2l", "2l_10l", "above_10l"] | None = None
    operatingStates: list[str] = []
    mandis: list[str] = []
    logoPath: str | None = None


class FarmLandlordRoleProfile(BaseModel):
    totalLandAcres: float


class EquipmentRentalRoleProfile(BaseModel):
    machineType: str
    machineCount: int = 1


class InstructorRoleProfile(BaseModel):
    expertise: list[str]
    qualification: str = ""


class MilkSellerRoleProfile(BaseModel):
    businessName: str = ""
    deliveryArea: str = ""
    milkTypesSold: list[str] = []
    avgDailyLiters: float = 0.0
    homeDelivery: bool = True
    shopSales: bool = False
    settlementUpi: str | None = None


class CustomerRoleProfile(BaseModel):
    interests: list[str] = []
    preferredCategories: list[str] = []


ROLE_PROFILE_MODELS: dict[str, type[BaseModel]] = {
    "transport": TransportRoleProfile,
    "transporter": TransportRoleProfile,
    "seller": SellerRoleProfile,
    "farmLandlord": FarmLandlordRoleProfile,
    "landlord": FarmLandlordRoleProfile,
    "farm landlord": FarmLandlordRoleProfile,
    "equipmentRental": EquipmentRentalRoleProfile,
    "equipmentOwner": EquipmentRentalRoleProfile,
    "instructor": InstructorRoleProfile,
    "milkSeller": MilkSellerRoleProfile,
    "customer": CustomerRoleProfile,
}
