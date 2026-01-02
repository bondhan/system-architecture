package domain

import (
	"reflect"
	"testing"
)

func strPtr(s string) *string {
	return &s
}

func TestUser_Create(t *testing.T) {
	type args struct {
		firstname string
		lastname  *string
		email     string
		mobile    string
	}
	tests := []struct {
		name    string
		args    args
		want    *User
		wantErr bool
	}{
		{
			name: "Normal Create User",
			args: args{
				firstname: "Bondhan",
				lastname:  strPtr("Novandy"),
				email:     "Bondhan@example.com",
				mobile:    "08881234567",
			},
			want: &User{
				FirstName: "bondhan",
				LastName:  strPtr("novandy"),
				Email:     "bondhan@example.com",
				Mobile:    "08881234567",
			},
			wantErr: false,
		},
		{
			name: "Normal Create User, Lastname is empty",
			args: args{
				firstname: "Bondhan",
				email:     "Bondhan@example.com",
				mobile:    "08881234567",
			},
			want: &User{
				FirstName: "bondhan",
				LastName:  nil,
				Email:     "bondhan@example.com",
				Mobile:    "08881234567",
			},
			wantErr: false,
		},
		{
			name: "Normal Create User, Lastname consists of more than 2 words",
			args: args{
				firstname: "Bondhan",
				lastname:  strPtr("Novandy Madjid Saleh"),
				email:     "Bondhan@example.com",
				mobile:    "08881234567",
			},
			want: &User{
				FirstName: "bondhan",
				LastName:  strPtr("novandy madjid saleh"),
				Email:     "bondhan@example.com",
				Mobile:    "08881234567",
			},
			wantErr: false,
		},
		{
			name: "Invalid firstname contains symbol",
			args: args{
				firstname: "Bondhan@",
				lastname:  strPtr("Novandy"),
				email:     "Bondhan@example.com",
				mobile:    "08881234567",
			},
			want:    nil,
			wantErr: true,
		},
		{
			name: "Invalid firstname, multiple workds",
			args: args{
				firstname: "Bondhan Second",
				lastname:  nil,
				email:     "Bondhan@example.com",
				mobile:    "08881234567",
			},
			want:    nil,
			wantErr: true,
		},
		{
			name: "Invalid lastname",
			args: args{
				firstname: "Bondhan@",
				lastname:  strPtr("Novandy @"),
				email:     "Bondhan@example.com",
				mobile:    "08881234567",
			},
			want:    nil,
			wantErr: true,
		},
		{
			name: "Invalid email",
			args: args{
				firstname: "Bondhan",
				lastname:  strPtr("Novandy"),
				email:     "Bondhan@@example.com",
				mobile:    "08881234567",
			},
			want:    nil,
			wantErr: true,
		},
		{
			name: "Invalid mobile",
			args: args{
				firstname: "Bondhan",
				lastname:  strPtr("Novandy"),
				email:     "Bondhan@example.com",
				mobile:    "08881234567a",
			},
			want:    nil,
			wantErr: true,
		},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			u := &UserDomain{}
			got, err := u.Create(tt.args.firstname, tt.args.lastname, tt.args.email, tt.args.mobile)
			if (err != nil) != tt.wantErr {
				t.Errorf("Create() error = %v, wantErr %v", err, tt.wantErr)
				return
			}
			if !reflect.DeepEqual(got, tt.want) {
				t.Errorf("Create() got = %v, want %v", got, tt.want)
			}
		})
	}
}
