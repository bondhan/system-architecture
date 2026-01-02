# Auth
## Introduction

The **auth** module functions for authentication purpose. It validates the provided username password and then return JWT token to be used by the client. The JWT token then can be used to call the API of user (from user module), 

The **auth** module is specifically built using _layered_ architecture. In this architecture the data is passed from top to buttom, in way similar to:

presentation &rarr; application &rarr; query &rarr; model

model is the representation of table or databse. 

## Particular

### Pros
- This is very straight forward
- The flow of data coming from top to down

### Cons
- Changing the underlying technology, for example database needs refactoring in the query layer