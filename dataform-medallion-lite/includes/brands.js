// Fonte única de verdade: quais marcas existem e de onde vêm os dados brutos de cada plataforma.
// Marca nova = uma entrada aqui. Nenhum .sqlx novo.
const brands = [
  {
    id: "brand_a",
    raw_dataset: "raw_brand_a",
    platforms: {
      meta_ads: "meta_ads_insights",
      google_ads: "google_ads_ad_group_ad",
      tiktok_ads: "tiktok_ads_campaign_daily",
    },
  },
  {
    id: "brand_b",
    raw_dataset: "raw_brand_b",
    platforms: {
      meta_ads: "meta_ads_insights",
      google_ads: "google_ads_ad_group_ad",
    },
  },
];

module.exports = { brands };
