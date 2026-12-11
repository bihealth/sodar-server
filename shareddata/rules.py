import rules


# Predicates -------------------------------------------------------------


# None needed right now


# Rules ------------------------------------------------------------------


# Rules should not be needed, use permissions for user rights


# Permissions ------------------------------------------------------------


# Allow viewing shared data set list
rules.add_perm('shareddata.view_list', rules.is_authenticated)

# Allow viewing shared data set details
rules.add_perm('shareddata.view_detail', rules.is_authenticated)

# Allow creating data sets and associated objects
rules.add_perm('shareddata.create', rules.is_superuser)

# Allow updating data sets and associated objects
rules.add_perm('shareddata.update', rules.is_superuser)
