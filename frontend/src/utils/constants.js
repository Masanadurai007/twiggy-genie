export const DIETS = [
  { value: 'veg', label: 'Veg' },
  { value: 'nonveg', label: 'Non-veg' },
  { value: 'jain', label: 'Jain' },
  { value: 'eggetarian', label: 'Eggetarian' },
]
export const ALLERGENS = [
  { value: 'peanut', label: 'Peanut' },
  { value: 'tree_nut', label: 'Tree nut' },
  { value: 'dairy', label: 'Dairy' },
  { value: 'gluten', label: 'Gluten' },
  { value: 'soy', label: 'Soy' },
  { value: 'egg', label: 'Egg' },
  { value: 'shellfish', label: 'Shellfish' },
]
export const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune']
export const CUISINES = ['South Indian', 'North Indian', 'Chinese', 'Biryani', 'Street Food', 'Healthy', 'Seafood', 'Desserts']
export const STATUS_FLOW = ['PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED']
export const STATUS_LABEL = {
  PLACED: 'Placed', ACCEPTED: 'Accepted', PREPARING: 'Preparing', OUT_FOR_DELIVERY: 'Out for delivery',
  DELIVERED: 'Delivered', CANCELLED: 'Cancelled',
}
export const TOOLS = [
  ['search_restaurants', 'Filter by cuisine, dish, price, rating, spice and delivery ETA. Only safe dishes are returned.', 'query, cuisine, dish_query, max_price, min_rating, max_eta_minutes, min_spice, veg_only, …'],
  ['get_menu', 'A restaurant menu with a safe_for_you flag on every dish.', 'restaurant_id, safe_only'],
  ['add_to_cart', 'Adds a dish. Allergen, diet and closed-restaurant rules are enforced by the server.', 'dish_id, quantity, mode, replace_cart'],
  ['view_cart', 'Items, totals, ETA and any rule violations in the current cart.', '(none)'],
  ['preview_order', 'Validates the cart and returns a one-time, expiring confirmation id.', '(none)'],
  ['place_order', 'Needs that confirmation id. Over budget or above ₹2,000 needs a second yes.', 'confirmation_id, acknowledge'],
  ['track_order', 'Status and timeline of an order, or the latest active one.', 'order_id?'],
  ['cancel_order', 'Only while the order is PLACED or ACCEPTED.', 'order_id'],
]
