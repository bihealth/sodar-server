import rules


# Predicates -------------------------------------------------------------


@rules.predicate
def is_manage_user(user, obj):
    """
    Whether or not the user is set as the manage_user for the data set
    """
    return user == obj.manage_user


# Rules ------------------------------------------------------------------


# Rules should not be needed, use permissions for user rights


# Permissions ------------------------------------------------------------


# Allow viewing shared data set list
rules.add_perm('shareddata.view_list', rules.is_authenticated)

# Allow viewing shared data set details
rules.add_perm('shareddata.view_detail', rules.is_authenticated)

# Allow creating data sets and associated objects
rules.add_perm('shareddata.create', rules.is_superuser)

# Allow updating data set
rules.add_perm(
    'shareddata.update_data_set', rules.is_superuser | is_manage_user
)

# Allow deleting data set
rules.add_perm(
    'shareddata.delete_data_set', rules.is_superuser | is_manage_user
)

# Allow validating data set
rules.add_perm('shareddata.validate', rules.is_superuser | is_manage_user)
