# ************************************************************************* #
#                                                                           #
#                                                      :::      ::::::::    #
#  state.py                                          :+:      :+:    :+:    #
#                                                  +:+ +:+         +:+      #
#  By: fcaval <fcaval@student.42.fr>             +#+  +:+       +#+         #
#                                              +#+#+#+#+#+   +#+            #
#  Created: 2026/05/18 15:07:08 by fcaval          #+#    #+#               #
#  Updated: 2026/05/26 17:03:40 by fcaval          ###   ########.fr        #
#                                                                           #
# ************************************************************************* #

from enum import Enum, auto


class State(Enum):
    START = auto()
    AFTER_OPEN = auto()
    AFTER_NAME_KEY = auto()
    AFTER_NAME_COLON = auto()
    AFTER_NAME_VALUE = auto()
    AFTER_COMMA = auto()
    AFTER_PARAMS_KEY = auto()
    AFTER_PARAMS_COLON = auto()
    IN_PARAMS = auto()
    AFTER_PARAM_KEY = auto()
    AFTER_PARAM_COLON = auto()
    AFTER_PARAM_VALUE = auto()
    AFTER_PARAM_CLOSE = auto()
    DONE = auto()
