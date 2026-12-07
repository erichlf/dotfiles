# When to Mock

Mock at **system boundaries** only:

- External APIs (payment, email, etc.)
- Databases (sometimes - prefer test DB)
- Time/randomness
- File system (sometimes)

Don't mock:

- Your own classes/modules
- Internal collaborators
- Anything you control

## Designing for Mockability

At system boundaries, design interfaces that are easy to mock:

**1. Use dependency injection**

Pass external dependencies in rather than creating them internally:

```cpp
// Easy to mock
ChargeResult processPayment(const Order& order, PaymentClient& paymentClient) {
  return paymentClient.charge(order.total);
}

// Hard to mock
ChargeResult processPayment(const Order& order) {
  StripeClient client(std::getenv("STRIPE_KEY"));
  return client.charge(order.total);
}
```

**2. Prefer SDK-style interfaces over generic fetchers**

Create specific functions for each external operation instead of one generic function with conditional logic:

```cpp
// GOOD: Each method is independently mockable
class Api {
 public:
  virtual ~Api() = default;
  virtual User getUser(UserId id) = 0;
  virtual std::vector<Order> getOrders(UserId userId) = 0;
  virtual Order createOrder(const OrderRequest& data) = 0;
};

// BAD: Mocking requires conditional logic inside the mock
class Api {
 public:
  virtual ~Api() = default;
  virtual Response fetch(const std::string& endpoint,
                         const RequestOptions& options) = 0;
};
```

The SDK approach means:
- Each mock returns one specific shape
- No conditional logic in test setup
- Easier to see which endpoints a test exercises
- Type safety per endpoint
