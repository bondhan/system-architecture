package presenter

import (
	"encoding/json"
	"fmt"
	"net/http"
	"strings"

	"github.com/go-ozzo/ozzo-validation/v4"
)

type authReq struct {
	UserID   int64  `json:"user_id"`
	Password string `json:"password"`
}

func (a authReq) Validate() error {
	return validation.ValidateStruct(&a,
		validation.Field(&a.UserID, validation.Required),
		validation.Field(&a.Password, validation.Required, validation.Length(8, 16)),
	)
}

func NewAuthReq(r *http.Request) (req *authReq, err error) {
	decoder := json.NewDecoder(r.Body)
	if err := decoder.Decode(&req); err != nil {
		if strings.Contains(err.Error(), "EOF") {
			return req, fmt.Errorf("empty body")
		}
		return req, err
	}

	err = req.Validate()
	if err != nil {
		return nil, fmt.Errorf("error validating request: %s", err)
	}

	return req, nil
}
