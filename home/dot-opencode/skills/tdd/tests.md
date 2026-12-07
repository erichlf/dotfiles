# Good and Bad Tests

## Good Tests

**Integration-style**: Test through real interfaces, not mocks of internal parts.

```cpp
// GOOD: Tests observable behavior
TEST(Checkout, UserCanCheckoutWithValidCart) {
  Cart cart;
  cart.add(product);
  const auto result = checkout(cart, paymentMethod);
  EXPECT_EQ(result.status, OrderStatus::Confirmed);
}
```

Characteristics:

- Tests behavior users/callers care about
- Uses public API only
- Survives internal refactors
- Describes WHAT, not HOW
- One logical assertion per test

## Bad Tests

**Implementation-detail tests**: Coupled to internal structure.

```cpp
// BAD: Tests implementation details
TEST(Checkout, CallsPaymentServiceProcess) {
  MockPaymentService mockPayment;
  EXPECT_CALL(mockPayment, process(cart.total())).Times(1);
  checkout(cart, mockPayment);
}
```

Red flags:

- Mocking internal collaborators
- Testing private methods
- Asserting on call counts/order
- Test breaks when refactoring without behavior change
- Test name describes HOW not WHAT
- Verifying through external means instead of interface

```cpp
// BAD: Bypasses interface to verify
TEST(Users, CreateUserSavesToDatabase) {
  createUser({.name = "Alice"});
  const auto row = db.query("SELECT * FROM users WHERE name = ?", {"Alice"});
  EXPECT_TRUE(row.has_value());
}

// GOOD: Verifies through interface
TEST(Users, CreateUserMakesUserRetrievable) {
  const auto user = createUser({.name = "Alice"});
  const auto retrieved = getUser(user.id);
  EXPECT_EQ(retrieved.name, "Alice");
}
```

**Tautological tests**: Expected value restates the implementation, so the test passes by construction.

```cpp
// BAD: Expected value is recomputed the way the code computes it
TEST(Totals, CalculateTotalSumsLineItems) {
  const std::vector<LineItem> items{{.price = 10}, {.price = 5}};
  const auto expected = std::accumulate(
      items.begin(), items.end(), 0,
      [](int sum, const LineItem& i) { return sum + i.price; });
  EXPECT_EQ(calculateTotal(items), expected);
}

// GOOD: Expected value is an independent, known literal
TEST(Totals, CalculateTotalSumsLineItems) {
  EXPECT_EQ(calculateTotal({{.price = 10}, {.price = 5}}), 15);
}
```
