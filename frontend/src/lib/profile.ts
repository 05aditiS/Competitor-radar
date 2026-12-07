import type { BusinessProfile } from "./api";

export const emptyProfile: BusinessProfile = {
  company_name: "",
  product: "",
  customers: "",
  price_point: "",
  differentiators: "",
};

export function isProfileComplete(profile: BusinessProfile): boolean {
  return Boolean(
    profile.company_name.trim() &&
      profile.product.trim() &&
      profile.customers.trim() &&
      profile.price_point.trim() &&
      profile.differentiators.trim(),
  );
}
