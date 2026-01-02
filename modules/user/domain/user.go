package domain

import (
	"regexp"
	"strings"

	"github.com/go-ozzo/ozzo-validation/v4"
	"github.com/go-ozzo/ozzo-validation/v4/is"
)

type User struct {
	FirstName string  `json:"firstName"`
	LastName  *string `json:"lastName,omitempty"`
	Email     string  `json:"email"`
	Mobile    string  `json:"mobile"`
}

type UserDomain struct {
}

type IUser interface {
	Create(string, *string, string, string) error
}

func (u *UserDomain) Create(firstname string, lastname *string, email string, mobile string) (*User, error) {

	user := &User{}

	// business rules firstname must exist and length between 1 and 32 characters
	// firstname must not contain symbol
	err := validation.Validate(firstname,
		validation.Required,
		validation.Length(1, 32),
		validation.Match(regexp.MustCompile(`^[A-Za-z]+$`)).
			Error("must not contain symbols"),
	)
	if err != nil {
		return nil, err
	}
	user.FirstName = strings.ToLower(firstname)

	// if lastname is specified, it can contain more words (separated by space)
	if lastname != nil {
		err = validation.Validate(lastname,
			validation.Required,
			validation.Length(1, 32),
		)
		if err != nil {
			return nil, err
		}
		loweredLastName := strings.ToLower(*lastname)
		user.LastName = &loweredLastName
	}

	// validate email
	err = validation.Validate(email,
		validation.Required,
		is.Email)
	if err != nil {
		return nil, err
	}
	user.Email = strings.ToLower(email)

	// validate mobile phone
	err = validation.Validate(mobile,
		validation.Required,
		validation.Match(regexp.MustCompile(`^[0-9]{10,15}$`)).
			Error("invalid mobile number"))
	if err != nil {
		return nil, err
	}
	user.Mobile = mobile

	return user, nil
}
