const CUISINE_IMAGE = {
  'South Indian': '/images/cuisine-south-indian.jpg',
  'North Indian': '/images/cuisine-indian.jpg',
  Biryani: '/images/cuisine-biryani.jpg',
  Chinese: '/images/cuisine-asian.jpg',
  'Street Food': '/images/cuisine-street-food.jpg',
  Healthy: '/images/cuisine-healthy.jpg',
  Seafood: '/images/cuisine-seafood.jpg',
  Desserts: '/images/cuisine-dessert.jpg',
}

export const FOOD_CATEGORIES = [
  { key: '', label: 'All Food', img: '/images/hero-banner.jpg' },
  { key: 'Biryani', label: 'Biryani', img: '/images/cuisine-biryani.jpg' },
  { key: 'South Indian', label: 'South Indian', img: '/images/cuisine-south-indian.jpg' },
  { key: 'North Indian', label: 'North Indian', img: '/images/cuisine-indian.jpg' },
  { key: 'Chinese', label: 'Chinese', img: '/images/cuisine-asian.jpg' },
  { key: 'Healthy', label: 'Healthy', img: '/images/cuisine-healthy.jpg' },
  { key: 'Street Food', label: 'Street Food', img: '/images/cuisine-street-food.jpg' },
  { key: 'Seafood', label: 'Seafood', img: '/images/cuisine-seafood.jpg' },
  { key: 'Desserts', label: 'Desserts', img: '/images/cuisine-dessert.jpg' },
]

export function cuisineImage(cuisine) {
  return CUISINE_IMAGE[cuisine] || '/images/hero-banner.jpg'
}

export function dishImage(name = '', cuisine = '') {
  const n = name.toLowerCase()
  if (/brownie|custard|rasmalai|gulab jamun|chikki|cake|ice cream|kulfi|halwa|kheer|sweet|dessert/.test(n)) {
    return '/images/cuisine-dessert.jpg'
  }
  if (/salad|quinoa|sprouts|grilled chicken bowl|millet|khichdi|smoothie|oats|healthy|keto/.test(n)) {
    return '/images/cuisine-healthy.jpg'
  }
  if (/prawn|fish|crab|coastal|seafood/.test(n)) {
    return '/images/cuisine-seafood.jpg'
  }
  if (/biryani|jeera rice/.test(n)) {
    return '/images/cuisine-biryani.jpg'
  }
  if (/pani puri|pav bhaji|vada pav|bhel|dabeli|kathi roll|chaat/.test(n)) {
    return '/images/cuisine-street-food.jpg'
  }
  if (/dosa|idli|medu vada|upma|lemon rice|chettinad|sambar/.test(n)) {
    return '/images/cuisine-south-indian.jpg'
  }
  if (/noodle|fried rice|manchurian|kung pao|chilli paneer|schezwan|hakka|momos|dim sum/.test(n)) {
    return '/images/cuisine-asian.jpg'
  }
  if (/butter chicken|paneer|dal|chole|rogan josh|paratha|naan|veg thali/.test(n)) {
    return '/images/cuisine-indian.jpg'
  }
  if (cuisine && CUISINE_IMAGE[cuisine]) return CUISINE_IMAGE[cuisine]
  return '/images/cuisine-indian.jpg'
}
