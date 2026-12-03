export type BrandConfig = {
  platformName: string
  vendorName?: string
  vendorLogoUrl?: string
  accentColor?: string
  riderImageUrl: string
  vendorImageUrl: string
  deliveryImageUrl: string
}

export const defaultBrand: BrandConfig = {
  platformName: 'Easybox',
  vendorName: undefined,
  vendorLogoUrl: undefined,
  accentColor: '#EC008C',
  riderImageUrl: '/brand/easybox-rider.png',
  vendorImageUrl: '/brand/easybox-vendor.jpg',
  deliveryImageUrl: '/brand/easybox-delivery.png',
}
